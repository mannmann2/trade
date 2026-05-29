"""Congressional trade ingest via Capitol Trades, plus legislator metadata
from the public unitedstates/congress-legislators dataset.

Both ingest jobs are idempotent and safe to re-run.
"""
import hashlib
import re
from datetime import datetime
from typing import Iterable

import httpx
from bs4 import BeautifulSoup

import db

UA = "trade-dash/0.1 armanmann2@gmail.com"
CAPITOL_BASE = "https://www.capitoltrades.com/trades"
LEGISLATORS_URL = (
    "https://raw.githubusercontent.com/unitedstates/"
    "congress-legislators/main/legislators-current.yaml"
)
COMMITTEES_URL = (
    "https://raw.githubusercontent.com/unitedstates/"
    "congress-legislators/main/committee-membership-current.yaml"
)
CONGRESS_API_BASE = "https://api.congress.gov/v3"


# ── parse helpers ───────────────────────────────────────────────────────────

_POL_RE = re.compile(r"\s(Republican|Democrat|Independent|Libertarian)\s+(House|Senate)\s*$")
_TICKER_RE = re.compile(r"\s+([A-Z0-9.\-]{1,8}):([A-Z]{2})\s*$")


def _parse_politician(text: str) -> dict:
    parts = text.rsplit(" ", 1)
    state = parts[1] if len(parts) > 1 else ""
    rest = parts[0]
    m = _POL_RE.search(rest)
    if not m:
        return {"full_name": rest.strip(), "party": "", "chamber": "", "state": state}
    return {
        "full_name": rest[: m.start()].strip(),
        "party": m.group(1),
        "chamber": m.group(2),
        "state": state,
    }


def _parse_issuer(text: str) -> dict:
    m = _TICKER_RE.search(text)
    if not m:
        return {"company": text.strip(), "ticker": None, "exchange": None}
    return {
        "company": text[: m.start()].strip(),
        "ticker": m.group(1),
        "exchange": m.group(2),
    }


def _parse_date(text: str) -> str | None:
    for fmt in ("%d %b %Y", "%d %B %Y"):
        try:
            return datetime.strptime(text.strip(), fmt).date().isoformat()
        except ValueError:
            continue
    return None


def _parse_lag(text: str) -> int | None:
    m = re.search(r"(\d+)", text)
    return int(m.group(1)) if m else None


def _parse_price(text: str) -> float | None:
    m = re.search(r"[\d,.]+", text.replace("$", ""))
    if not m:
        return None
    try:
        return float(m.group(0).replace(",", ""))
    except ValueError:
        return None


def _trade_id(full_name: str, ticker: str | None, traded: str | None, published: str | None) -> str:
    raw = f"{full_name}|{ticker or ''}|{traded or ''}|{published or ''}"
    return hashlib.sha1(raw.encode()).hexdigest()[:20]


# ── Capitol Trades scraper ──────────────────────────────────────────────────

def _fetch_page(page: int, page_size: int = 100) -> list[dict]:
    url = f"{CAPITOL_BASE}?pageSize={page_size}&page={page}"
    r = httpx.get(url, headers={"User-Agent": UA}, timeout=30, follow_redirects=True)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    table = soup.find("table")
    if not table:
        return []
    out: list[dict] = []
    for tr in table.find_all("tr")[1:]:
        cells = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
        if len(cells) < 9:
            continue
        pol = _parse_politician(cells[0])
        iss = _parse_issuer(cells[1])
        published = _parse_date(cells[2])
        traded = _parse_date(cells[3])
        out.append({
            **pol,
            **iss,
            "published_date": published,
            "traded_date": traded,
            "filed_lag_days": _parse_lag(cells[4]),
            "owner": cells[5],
            "side": cells[6].lower(),
            "amount_range": cells[7],
            "price": _parse_price(cells[8]),
            "source_url": "https://www.capitoltrades.com/",
            "asset_type": "stock" if iss["ticker"] else "other",
        })
    return out


def ingest_recent(days: int = 180, max_pages: int = 200) -> dict:
    """Scrape trades published within the last `days` days.

    Capitol Trades returns results newest-first. We stop as soon as the first
    (newest) trade on a page is already in our DB — everything older is already
    stored too, so there's nothing left to fetch. On a typical daily run this
    means only 1-2 HTTP requests instead of 50+.
    """
    from datetime import date, timedelta
    cutoff = (date.today() - timedelta(days=days)).isoformat()

    fetched = 0
    total_new = 0
    for page in range(1, max_pages + 1):
        page_rows = _fetch_page(page)
        if not page_rows:
            break
        fetched += len(page_rows)

        rows_for_page = []
        for r in page_rows:
            if (r.get("published_date") or "") < cutoff:
                continue
            tid = _trade_id(r["full_name"], r["ticker"], r["traded_date"], r["published_date"])
            rows_for_page.append((
                tid, None, r["full_name"], r["party"], r["chamber"], r["state"],
                r["ticker"], r["exchange"], r["company"],
                r["side"], r["traded_date"], r["published_date"], r["filed_lag_days"],
                r["amount_range"], r["price"], r["owner"], r["asset_type"], r["source_url"],
            ))

        n_before = db.query_one("SELECT COUNT(*) AS n FROM legislator_trades")["n"]
        if rows_for_page:
            db.execute_many(
                "INSERT OR IGNORE INTO legislator_trades ("
                "  id, bioguide_id, full_name, party, chamber, state,"
                "  ticker, exchange, company, side, traded_date, published_date, filed_lag_days,"
                "  amount_range, price, owner, asset_type, source_url"
                ") VALUES (?,?,?,?,?,?, ?,?,?,?,?,?,?, ?,?,?,?,?)",
                rows_for_page,
            )
        n_after = db.query_one("SELECT COUNT(*) AS n FROM legislator_trades")["n"]
        page_new = n_after - n_before
        total_new += page_new

        # If nothing on this page was new, all subsequent pages are also
        # already stored — safe to stop regardless of published_date ordering.
        if page_new == 0:
            break

        # Also stop once the oldest trade on this page is beyond the date window
        oldest = min((r.get("published_date") or "9999") for r in page_rows)
        if oldest < cutoff:
            break

    backfill_bioguide_ids()
    total = db.query_one("SELECT COUNT(*) AS n FROM legislator_trades")["n"]
    return {"fetched": fetched, "new": total_new, "total": total}


# ── legislator metadata (party / committee / bioguide_id) ───────────────────

def _yaml_safe_load(text: str):
    # avoid hard PyYAML dep; legislators-current.yaml has a strict structure
    # but is large — use PyYAML if available, otherwise return None and let
    # the caller report a soft failure.
    try:
        import yaml  # type: ignore
    except ImportError:
        return None
    return yaml.safe_load(text)


def ingest_legislators() -> dict:
    """Pull legislators-current.yaml. Soft-fails if PyYAML isn't installed."""
    r = httpx.get(LEGISLATORS_URL, headers={"User-Agent": UA}, timeout=30)
    r.raise_for_status()
    data = _yaml_safe_load(r.text)
    if data is None:
        return {"error": "pyyaml not installed; skipping", "stored": 0}
    rows: list[tuple] = []
    for entry in data:
        bio = entry.get("id", {}).get("bioguide")
        if not bio:
            continue
        names = entry.get("name", {})
        full_name = " ".join(filter(None, [names.get("first"), names.get("last")]))
        terms = entry.get("terms") or [{}]
        last_term = terms[-1]
        chamber = "Senate" if last_term.get("type") == "sen" else "House"
        twitter = entry.get("social", {}).get("twitter") or None
        rows.append((
            bio, full_name, chamber,
            (last_term.get("party") or "")[:1] or last_term.get("party") or "",
            last_term.get("state"),
            str(last_term.get("district")) if last_term.get("district") is not None else None,
            None, None, twitter,
        ))
    db.execute_many(
        "INSERT OR REPLACE INTO legislators "
        "(bioguide_id, full_name, chamber, party, state, district, leadership_role, photo_url, twitter_account) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        rows,
    )
    return {"stored": len(rows)}


def ingest_committees(congress: int = 119) -> dict:
    """Pull committee-membership-current.yaml."""
    r = httpx.get(COMMITTEES_URL, headers={"User-Agent": UA}, timeout=30)
    r.raise_for_status()
    data = _yaml_safe_load(r.text)
    if data is None:
        return {"error": "pyyaml not installed; skipping", "stored": 0}
    rows: list[tuple] = []
    for committee, members in data.items():
        for m in members or []:
            bio = m.get("bioguide")
            if not bio:
                continue
            role = m.get("title") or "Member"
            rows.append((bio, congress, committee, role))
    db.execute_many(
        "INSERT OR REPLACE INTO legislator_committees "
        "(bioguide_id, congress, committee, role) VALUES (?, ?, ?, ?)",
        rows,
    )
    return {"stored": len(rows)}


def ingest_member_stats(bioguide_id: str) -> dict:
    """Fetch congress.gov member profile for one legislator and persist it."""
    from config import CONGRESS_API_KEY
    if not CONGRESS_API_KEY:
        return {"error": "CONGRESS_API_KEY not set"}
    r = httpx.get(
        f"{CONGRESS_API_BASE}/member/{bioguide_id}",
        params={"format": "json", "api_key": CONGRESS_API_KEY},
        headers={"User-Agent": UA},
        timeout=15,
    )
    r.raise_for_status()
    m = r.json().get("member", {})
    if not m:
        return {"error": "no member data returned"}

    # Derive leadership_role from most recent leadership entry
    leadership = m.get("leadership") or []
    leadership_role = leadership[-1].get("type") if leadership else None

    # Photo from official congress.gov depiction
    photo_url = (m.get("depiction") or {}).get("imageUrl") or None

    db.execute(
        """UPDATE legislators SET
             bills_sponsored      = ?,
             bills_cosponsored    = ?,
             official_url         = ?,
             photo_url            = ?,
             birth_year           = ?,
             leadership_role      = ?,
             congress_updated_at  = datetime('now')
           WHERE bioguide_id = ?""",
        (m.get("sponsoredLegislation") or {}).get("count"),
        (m.get("cosponsoredLegislation") or {}).get("count"),
        m.get("officialWebsiteUrl"),
        photo_url,
        m.get("birthYear"),
        leadership_role,
        bioguide_id,
    )
    return {"bioguide_id": bioguide_id, "ok": True}


def ingest_all_member_stats() -> dict:
    """Fetch congress.gov profiles for every legislator that has trades."""
    from config import CONGRESS_API_KEY
    if not CONGRESS_API_KEY:
        return {"error": "CONGRESS_API_KEY not set"}
    rows = db.query(
        "SELECT DISTINCT bioguide_id FROM legislator_trades WHERE bioguide_id IS NOT NULL"
    )
    import time
    ok = failed = 0
    for row in rows:
        try:
            res = ingest_member_stats(row["bioguide_id"])
            if "error" in res:
                failed += 1
            else:
                ok += 1
            time.sleep(0.2)  # 5 req/s, under congress.gov rate limit
        except Exception:
            failed += 1
    return {"ok": ok, "failed": failed}


def backfill_bioguide_ids() -> int:
    """Match legislator_trades.full_name onto legislators.full_name."""
    n = db.execute("""
        UPDATE legislator_trades
        SET bioguide_id = (
            SELECT bioguide_id FROM legislators
            WHERE legislators.full_name = legislator_trades.full_name
        )
        WHERE bioguide_id IS NULL
    """)
    return n


# ── reads ───────────────────────────────────────────────────────────────────

def recent_trades(days: int = 30, limit: int = 500, party: str | None = None,
                  chamber: str | None = None, ticker: str | None = None) -> list[dict]:
    where = ["published_date >= date('now', ?)"]
    args: list = [f"-{days} days"]
    if party:
        where.append("party = ?"); args.append(party)
    if chamber:
        where.append("chamber = ?"); args.append(chamber)
    if ticker:
        where.append("ticker = ?"); args.append(ticker)
    sql = (
        f"SELECT * FROM legislator_trades WHERE {' AND '.join(where)} "
        f"ORDER BY published_date DESC, id DESC LIMIT ?"
    )
    args.append(limit)
    return db.query(sql, *args)


def trades_for_legislator(bioguide_id: str, limit: int = 100) -> list[dict]:
    return db.query(
        "SELECT * FROM legislator_trades WHERE bioguide_id = ? "
        "ORDER BY published_date DESC LIMIT ?",
        bioguide_id, limit,
    )


def legislator(bioguide_id: str) -> dict | None:
    leg = db.query_one("SELECT * FROM legislators WHERE bioguide_id = ?", bioguide_id)
    if not leg:
        return None
    leg["committees"] = db.query(
        "SELECT congress, committee, role FROM legislator_committees WHERE bioguide_id = ?",
        bioguide_id,
    )
    return leg


def ticker_aggregate(days: int = 30, limit: int = 50) -> list[dict]:
    """For the picker: tickers ranked by recent trade activity."""
    return db.query("""
        SELECT
          ticker,
          COUNT(*)                                            AS trade_count,
          SUM(CASE WHEN side = 'buy'  THEN 1 ELSE 0 END)      AS buys,
          SUM(CASE WHEN side = 'sell' THEN 1 ELSE 0 END)      AS sells,
          COUNT(DISTINCT full_name)                           AS unique_legislators,
          COUNT(DISTINCT party)                               AS unique_parties,
          MAX(published_date)                                 AS latest_published
        FROM legislator_trades
        WHERE published_date >= date('now', ?)
          AND ticker IS NOT NULL
        GROUP BY ticker
        ORDER BY trade_count DESC
        LIMIT ?
    """, f"-{days} days", limit)


def iter_distinct_tickers(days: int = 30) -> Iterable[str]:
    rows = db.query(
        "SELECT DISTINCT ticker FROM legislator_trades "
        "WHERE ticker IS NOT NULL AND published_date >= date('now', ?)",
        f"-{days} days",
    )
    return (r["ticker"] for r in rows)
