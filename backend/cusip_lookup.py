"""CUSIP -> ticker resolution with sqlite cache, backed by OpenFIGI."""
import time
import httpx

import db
from config import OPENFIGI_API_KEY

# OpenFIGI allows 100-item batches with a key, 10 without.
_BATCH_SIZE = 100 if OPENFIGI_API_KEY else 10

# ExchCodes that represent US-listed equities (NYSE, NASDAQ variants, CBOE, etc.)
_US_EXCH = {"US", "UN", "UW", "UA", "UC", "UR", "UF", "UV"}

_HEADERS: dict[str, str] = {"Content-Type": "application/json"}
if OPENFIGI_API_KEY:
    _HEADERS["X-OPENFIGI-APIKEY"] = OPENFIGI_API_KEY


def _best_ticker(data: list[dict]) -> tuple[str | None, str | None]:
    """Pick the best (ticker, name) from OpenFIGI results, preferring US-listed equities."""
    if not data:
        return None, None
    equities = [d for d in data if d.get("marketSector") == "Equity"]
    pool = equities or data
    us = [d for d in pool if d.get("exchCode") in _US_EXCH]
    best = us[0] if us else pool[0]
    return best.get("ticker"), best.get("name")


def get_cached_many(cusips: list[str]) -> dict[str, str | None]:
    if not cusips:
        return {}
    placeholders = ",".join("?" * len(cusips))
    rows = db.query(f"SELECT cusip, ticker FROM cusip_ticker WHERE cusip IN ({placeholders})", *cusips)
    return {r["cusip"]: r["ticker"] for r in rows}


def _openfigi_batch(cusips: list[str]) -> list[tuple[str, str | None, str | None]]:
    """One HTTP call to the mapping endpoint. Returns (cusip, ticker, name) per input."""
    body = [{"idType": "ID_CUSIP", "idValue": c} for c in cusips]
    try:
        r = httpx.post("https://api.openfigi.com/v3/mapping", json=body, headers=_HEADERS, timeout=30)
    except Exception:
        return [(c, None, None) for c in cusips]
    if r.status_code == 429:
        time.sleep(12)
        return _openfigi_batch(cusips)
    if r.status_code != 200:
        return [(c, None, None) for c in cusips]
    out: list[tuple[str, str | None, str | None]] = []
    for cusip, entry in zip(cusips, r.json()):
        data = entry.get("data") if isinstance(entry, dict) else None
        ticker, name = _best_ticker(data) if data else (None, None)
        out.append((cusip, ticker, name))
    return out


def _openfigi_name_search(name: str) -> tuple[str | None, str | None]:
    """Search OpenFIGI by company name, preferring US-listed equities.
    Used as fallback for foreign-domicile companies whose CUSIPs aren't in FIGI's CUSIP table."""
    try:
        r = httpx.post(
            "https://api.openfigi.com/v3/search",
            json={"query": name},
            headers=_HEADERS,
            timeout=20,
        )
        if r.status_code == 429:
            time.sleep(12)
            return _openfigi_name_search(name)
        if r.status_code != 200:
            return None, None
        return _best_ticker(r.json().get("data") or [])
    except Exception:
        return None, None


def resolve_many(cusips: list[str], names: dict[str, str] | None = None) -> dict[str, str | None]:
    """Resolve CUSIPs to tickers, using the cache first and OpenFIGI for misses.

    Pass `names` (cusip → company name from the filing) to enable a name-based
    fallback for any CUSIPs that the CUSIP lookup can't resolve — this covers
    foreign-domicile companies (e.g. Spotify, CRISPR) that trade on US exchanges
    but use non-US CUSIP prefixes that OpenFIGI doesn't index by CUSIP.
    """
    cached = get_cached_many(cusips)
    misses = [c for c in cusips if c not in cached]
    if not misses:
        return cached

    rows_to_insert: list[tuple] = []
    for i in range(0, len(misses), _BATCH_SIZE):
        for cusip, ticker, name in _openfigi_batch(misses[i : i + _BATCH_SIZE]):
            source = "openfigi" if ticker else "failed"
            rows_to_insert.append((cusip, ticker, name, source))
            cached[cusip] = ticker
    if rows_to_insert:
        db.execute_many(
            "INSERT OR REPLACE INTO cusip_ticker (cusip, ticker, name, source) VALUES (?, ?, ?, ?)",
            rows_to_insert,
        )

    # Name-based fallback for any that still failed (only possible if caller passed names)
    if names:
        for cusip in misses:
            if cached.get(cusip) is None and cusip in names:
                ticker, resolved_name = _openfigi_name_search(names[cusip])
                source = "openfigi" if ticker else "failed"
                db.execute(
                    "INSERT OR REPLACE INTO cusip_ticker (cusip, ticker, name, source) VALUES (?, ?, ?, ?)",
                    cusip, ticker, resolved_name or names[cusip], source,
                )
                cached[cusip] = ticker

    return cached


def resolve_failed(limit: int = 5000) -> dict:
    """Re-attempt resolution of all CUSIPs previously marked 'failed'.
    Pass 1: CUSIP-based batch lookup (handles most stocks).
    Pass 2: name-based search for CUSIPs OpenFIGI doesn't recognise by CUSIP
            (foreign-domicile companies that trade on US exchanges).
    Updates both cusip_ticker cache and fund_holdings.ticker."""
    failed = db.query("SELECT cusip FROM cusip_ticker WHERE source = 'failed' LIMIT ?", limit)
    cusips = [r["cusip"] for r in failed]
    if not cusips:
        return {"retried": 0, "resolved": 0, "updated_holdings": 0}

    resolved_map: dict[str, str] = {}

    # ── Pass 1: CUSIP lookup (batched) ───────────────────────────────────────
    rows_to_upsert: list[tuple] = []
    for i in range(0, len(cusips), _BATCH_SIZE):
        for cusip, ticker, name in _openfigi_batch(cusips[i : i + _BATCH_SIZE]):
            source = "openfigi" if ticker else "failed"
            rows_to_upsert.append((cusip, ticker, name, source))
            if ticker:
                resolved_map[cusip] = ticker
    if rows_to_upsert:
        db.execute_many(
            "INSERT OR REPLACE INTO cusip_ticker (cusip, ticker, name, source) VALUES (?, ?, ?, ?)",
            rows_to_upsert,
        )

    # ── Pass 2: name-based fallback for still-unresolved CUSIPs ─────────────
    # Chunk the IN clause to stay within SQLite's 999-variable limit.
    still_failed = [c for c in cusips if c not in resolved_map]
    name_map: dict[str, str] = {}
    for chunk_start in range(0, len(still_failed), 900):
        chunk = still_failed[chunk_start : chunk_start + 900]
        placeholders = ",".join("?" * len(chunk))
        rows = db.query(
            f"SELECT DISTINCT h.cusip, h.name FROM fund_holdings h "
            f"WHERE h.cusip IN ({placeholders}) AND h.name IS NOT NULL AND h.name != ''",
            *chunk,
        )
        for row in rows:
            name_map.setdefault(row["cusip"], row["name"])

    for cusip, holding_name in name_map.items():
        ticker, resolved_name = _openfigi_name_search(holding_name)
        source = "openfigi" if ticker else "failed"
        db.execute(
            "INSERT OR REPLACE INTO cusip_ticker (cusip, ticker, name, source) VALUES (?, ?, ?, ?)",
            cusip, ticker, resolved_name or holding_name, source,
        )
        if ticker:
            resolved_map[cusip] = ticker

    # ── Propagate all resolved tickers back to fund_holdings ────────────────
    # Single UPDATE covers everything resolved in this run plus any prior runs
    # whose tickers were never synced to holdings.
    updated = db.execute("""
        UPDATE fund_holdings
        SET ticker = (SELECT ticker FROM cusip_ticker WHERE cusip_ticker.cusip = fund_holdings.cusip)
        WHERE ticker IS NULL
          AND EXISTS (
              SELECT 1 FROM cusip_ticker
              WHERE cusip = fund_holdings.cusip AND ticker IS NOT NULL
          )
    """)
    # Also propagate to option rows (cusip like "BASE:Put" / "BASE:Call")
    for cusip, ticker in resolved_map.items():
        updated += db.execute(
            "UPDATE fund_holdings SET ticker = ? WHERE cusip LIKE ? AND ticker IS NULL",
            ticker, f"{cusip}:%",
        )

    return {"retried": len(cusips), "resolved": len(resolved_map), "updated_holdings": updated}


def set_manual(cusip: str, ticker: str, name: str = "") -> None:
    db.execute(
        "INSERT OR REPLACE INTO cusip_ticker (cusip, ticker, name, source) VALUES (?, ?, ?, 'manual')",
        cusip, ticker, name,
    )
