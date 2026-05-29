"""Trading 212 wrapper. All writes logged to t212_orders."""
import base64
import logging
import threading
from typing import Any

import httpx

import db
import earnings
from config import T212_API_KEY, T212_HOST

log = logging.getLogger("t212")

ENV = "live"  # single host (config.T212_HOST points at the live API)


class T212Error(Exception):
    def __init__(self, status: int, body: Any, url: str = ""):
        super().__init__(f"T212 HTTP {status}: {body}")
        self.status = status
        self.body = body
        self.url = url


def _headers() -> dict[str, str]:
    encoded = base64.b64encode(T212_API_KEY.encode()).decode()
    return {"Authorization": f"Basic {encoded}", "Accept": "application/json"}


def _request(method: str, path: str, *, params: dict | None = None, json: dict | None = None) -> Any:
    url = f"{T212_HOST}{path}"
    r = httpx.request(method, url, headers=_headers(), params=params, json=json, timeout=30)
    if r.status_code >= 400:
        try:
            body = r.json()
        except Exception:
            body = r.text
        raise T212Error(r.status_code, body, url)
    return r.json() if r.content else {}


def diag() -> dict:
    results = {}
    for label, path in [
        ("account", "/api/v0/equity/account/cash"),
        ("metadata", "/api/v0/equity/account/info"),
        ("positions", "/api/v0/equity/positions"),
        ("orders", "/api/v0/equity/orders"),
    ]:
        try:
            results[label] = {"ok": True}
            _request("GET", path)
        except T212Error as e:
            results[label] = {"ok": False, "status": e.status, "body": e.body}
    key = T212_API_KEY
    results["key_fingerprint"] = f"{key[:4]}...{key[-4:]}" if len(key) >= 8 else "***"
    return results


# ── account / portfolio reads ────────────────────────────────────────────────

def account() -> dict:
    return _request("GET", "/api/v0/equity/account/cash")


def metadata() -> dict:
    return _request("GET", "/api/v0/equity/account/info")


def positions() -> list[dict]:
    rows = _request("GET", "/api/v0/equity/positions")
    return [
        {
            "ticker": r["instrument"]["ticker"],
            "name": r["instrument"].get("name", ""),
            "currency": r["instrument"]["currency"],
            "quantity": r["quantity"],
            "averagePrice": r["averagePricePaid"],
            "currentPrice": r["currentPrice"],
            "ppl": r["walletImpact"]["unrealizedProfitLoss"],
            "fxPpl": r["walletImpact"].get("fxImpact"),
            "costGbp": r["walletImpact"]["totalCost"],
            "valueGbp": r["walletImpact"]["currentValue"],
        }
        for r in rows
    ]


# ── portfolio-change detection → earnings sync ───────────────────────────────

def _base_ticker(t212_ticker: str) -> str:
    """Strip the T212 suffix, e.g. 'SNPS_US_EQ' -> 'SNPS'."""
    return (t212_ticker or "").split("_")[0]


def _cached_positions() -> list[dict] | None:
    row = db.query_one("SELECT payload FROM t212_positions_cache WHERE env = ?", ENV)
    return db.jload(row["payload"]) if row else None


def _cache_positions(rows: list[dict]) -> None:
    db.execute(
        "INSERT OR REPLACE INTO t212_positions_cache (env, payload, updated_at) "
        "VALUES (?, ?, datetime('now'))",
        ENV, db.jdump(rows),
    )


def _refresh_earnings_async(added: list[str], removed: list[str]) -> None:
    """Refresh/prune earnings for changed tickers off the request path."""
    if not added and not removed:
        return

    def _work():
        try:
            if added:
                res = earnings.refresh_for(added)
                log.info("earnings refreshed for new holdings %s: %s", added, res)
            if removed:
                n = earnings.delete_for(removed)
                log.info("earnings pruned for exited holdings %s (%d rows)", removed, n)
        except Exception:
            log.exception("earnings sync failed (added=%s removed=%s)", added, removed)

    threading.Thread(target=_work, daemon=True).start()


def sync_positions() -> list[dict]:
    """Fetch live positions, and whenever the held set changes, refresh
    earnings for newly-held tickers and prune earnings for exited ones.
    Quantity-only changes are ignored (they don't move earnings dates)."""
    rows = positions()
    old = _cached_positions()
    new_tickers = {_base_ticker(r["ticker"]) for r in rows if r.get("ticker")}
    old_tickers = {_base_ticker(r["ticker"]) for r in (old or []) if r.get("ticker")}
    # On the very first sync (no cache yet) refresh everything currently held.
    if old is None:
        added, removed = sorted(new_tickers), []
    else:
        added = sorted(new_tickers - old_tickers)
        removed = sorted(old_tickers - new_tickers)
    _cache_positions(rows)
    _refresh_earnings_async(added, removed)
    return rows


def refresh_all_earnings() -> dict:
    """Refresh earnings for every currently-held ticker (manual / scheduled)."""
    rows = positions()
    tickers = sorted({_base_ticker(r["ticker"]) for r in rows if r.get("ticker")})
    return earnings.refresh_for(tickers)


def instruments(search: str | None = None) -> list[dict]:
    rows = _request("GET", "/api/v0/equity/metadata/instruments")
    if search:
        q = search.upper()
        rows = [r for r in rows if q in r.get("ticker", "").upper() or q in r.get("shortName", "").upper()]
    return rows


def orders() -> list[dict]:
    return _request("GET", "/api/v0/equity/orders")


# ── writes ──────────────────────────────────────────────────────────────────

def place_market(ticker: str, quantity: float) -> dict:
    body = {"ticker": ticker, "quantity": quantity}
    side = "buy" if quantity > 0 else "sell"
    try:
        resp = _request("POST", "/api/v0/equity/orders/market", json=body)
        db.execute(
            "INSERT INTO t212_orders (env, ticker, side, quantity, limit_price, status, response) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            "live", ticker, side, abs(quantity), None, "submitted", db.jdump(resp),
        )
        _refresh_earnings_async([_base_ticker(ticker)], [])
        return resp
    except T212Error as e:
        db.execute(
            "INSERT INTO t212_orders (env, ticker, side, quantity, limit_price, status, response) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            "live", ticker, side, abs(quantity), None, "rejected", db.jdump({"error": e.body}),
        )
        raise


def place_limit(ticker: str, quantity: float, limit_price: float, time_in_force: str = "DAY") -> dict:
    body = {
        "ticker": ticker, "quantity": quantity,
        "limitPrice": limit_price, "timeValidity": time_in_force,
    }
    side = "buy" if quantity > 0 else "sell"
    try:
        resp = _request("POST", "/api/v0/equity/orders/limit", json=body)
        db.execute(
            "INSERT INTO t212_orders (env, ticker, side, quantity, limit_price, status, response) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            "live", ticker, side, abs(quantity), limit_price, "submitted", db.jdump(resp),
        )
        _refresh_earnings_async([_base_ticker(ticker)], [])
        return resp
    except T212Error as e:
        db.execute(
            "INSERT INTO t212_orders (env, ticker, side, quantity, limit_price, status, response) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            "live", ticker, side, abs(quantity), limit_price, "rejected", db.jdump({"error": e.body}),
        )
        raise


def cancel(order_id: int | str) -> dict:
    return _request("DELETE", f"/api/v0/equity/orders/{order_id}")


def order_history(limit: int = 50) -> list[dict]:
    return db.query(
        "SELECT * FROM t212_orders ORDER BY id DESC LIMIT ?",
        limit,
    )
