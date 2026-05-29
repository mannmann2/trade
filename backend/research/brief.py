"""Pre-compute all *deterministic* sections of the research report.

These are the numerical and structural blocks: identity, valuation, financials,
peers, ownership, technicals, options_flow, consensus, macro_context, why_picked.

The agent receives this brief as input and only fills in the *analytical*
sections (snapshot, thesis, pillars, scenarios, catalysts, risks, news, flags,
horizon_views, sources).
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

import prices
import db
import funds_13f


# ── peers ───────────────────────────────────────────────────────────────────
# A pragmatic peer map. Real coverage would source this from a sector + size
# bucketing service; for a personal dashboard, a curated dict is fine.
PEER_MAP: dict[str, list[str]] = {
    "NVDA": ["AMD", "AVGO", "TSM", "INTC", "MRVL"],
    "AMD":  ["NVDA", "INTC", "AVGO", "MRVL"],
    "AAPL": ["MSFT", "GOOGL", "META", "AMZN"],
    "MSFT": ["AAPL", "GOOGL", "AMZN", "ORCL"],
    "GOOGL":["META", "AAPL", "MSFT", "AMZN"],
    "META": ["GOOGL", "SNAP", "PINS", "RDDT"],
    "AMZN": ["MSFT", "GOOGL", "WMT"],
    "TSLA": ["F", "GM", "RIVN", "BYDDY"],
    # Fallback: caller can substitute its own list.
}


def _peer_row(ticker: str) -> dict[str, Any]:
    ident = prices.identity(ticker)
    val = prices.valuation(ticker)
    return {
        "ticker": ticker,
        "mcap_b": ident.get("market_cap_b"),
        "pe_fwd": val.get("pe_fwd"),
        "ps_ttm": val.get("ps_ttm"),
        "gm_pct": None,  # filled below if quarterlies are available
        "perf_1m_pct": ident.get("change_1m_pct"),
    }


def _peers(ticker: str, sector: str | None = None) -> list[dict]:
    peers = PEER_MAP.get(ticker, [])
    if not peers:
        return []
    out = [_peer_row(p) for p in peers]
    # GM% from latest quarterly if cheap to fetch
    for row in out:
        qf = prices.quarterly_financials(row["ticker"], n=1)
        if qf:
            row["gm_pct"] = qf[0].get("gm_pct")
    return out


# ── why-picked ──────────────────────────────────────────────────────────────

def _why_picked(ticker: str, picker_row: dict | None) -> dict:
    trades = db.query("""
        SELECT id, full_name, party, chamber, state, side,
               traded_date, published_date, filed_lag_days, amount_range, price, owner
        FROM legislator_trades
        WHERE ticker = ? AND published_date >= date('now', '-30 days')
        ORDER BY published_date DESC
        LIMIT 25
    """, ticker)
    buys = sum(1 for t in trades if t["side"] == "buy")
    sells = sum(1 for t in trades if t["side"] == "sell")
    parties = sorted({t["party"] for t in trades if t["party"]})
    chambers = sorted({t["chamber"] for t in trades if t["chamber"]})
    summary = (
        f"{len(trades)} disclosed trades in 30d "
        f"({buys} buy, {sells} sell). "
        f"Party mix: {', '.join(parties) or '—'}. "
        f"Chambers: {', '.join(chambers) or '—'}."
    )
    return {
        "score": picker_row["score"] if picker_row else None,
        "summary": summary,
        "trades": trades,
    }


# ── ownership ───────────────────────────────────────────────────────────────

def _ownership(ticker: str) -> dict[str, Any]:
    consensus = funds_13f.ticker_consensus(ticker)
    quarter = consensus.get("quarter")
    holders_now = consensus.get("holders", [])
    holders_prev: list[dict] = []
    if quarter:
        prev_q_row = db.query_one(
            "SELECT MAX(quarter) AS q FROM fund_holdings WHERE quarter < ? AND ticker = ?",
            quarter, ticker,
        )
        prev_q = prev_q_row["q"] if prev_q_row else None
        if prev_q:
            holders_prev = db.query("""
                SELECT f.name AS fund_name, h.shares, h.value_usd
                FROM fund_holdings h JOIN funds f ON f.cik = h.cik
                WHERE h.ticker = ? AND h.quarter = ?
            """, ticker, prev_q)

    prev_by_name = {r["fund_name"]: r for r in holders_prev}
    movements: list[dict] = []
    for h in holders_now:
        prev = prev_by_name.get(h["fund_name"])
        if prev:
            delta_v = h["value_usd"] - prev["value_usd"]
            delta_s = h["shares"] - prev["shares"]
        else:
            delta_v = h["value_usd"]
            delta_s = h["shares"]
        movements.append({**h, "delta_value_m": round(delta_v / 1e6, 2),
                          "delta_shares_m": round(delta_s / 1e6, 3)})
    # Exits (in prev, not in now)
    cur_names = {h["fund_name"] for h in holders_now}
    for r in holders_prev:
        if r["fund_name"] not in cur_names:
            movements.append({
                "fund_name": r["fund_name"], "shares": 0, "value_usd": 0,
                "delta_value_m": -round(r["value_usd"] / 1e6, 2),
                "delta_shares_m": -round(r["shares"] / 1e6, 3),
            })

    buyers = sorted([m for m in movements if m["delta_value_m"] > 0],
                    key=lambda r: -r["delta_value_m"])[:5]
    sellers = sorted([m for m in movements if m["delta_value_m"] < 0],
                     key=lambda r: r["delta_value_m"])[:5]

    # Politician net direction last 30d
    pol = db.query_one("""
        SELECT
          SUM(CASE WHEN side='buy'  THEN 1 ELSE 0 END) AS buys,
          SUM(CASE WHEN side='sell' THEN 1 ELSE 0 END) AS sells
        FROM legislator_trades
        WHERE ticker = ? AND published_date >= date('now', '-30 days')
    """, ticker)
    pol_net = "neutral"
    if pol:
        if (pol["buys"] or 0) > (pol["sells"] or 0):
            pol_net = "net buy"
        elif (pol["sells"] or 0) > (pol["buys"] or 0):
            pol_net = "net sell"

    return {
        "quarter": quarter,
        "top_13f_buyers_last_q": buyers,
        "top_13f_sellers_last_q": sellers,
        "politician_net_30d": pol_net,
    }


# ── macro ───────────────────────────────────────────────────────────────────

def _macro_context() -> dict[str, Any]:
    """Single point-in-time market regime snapshot from yfinance."""
    spx = prices.identity("^GSPC")
    vix = prices.identity("^VIX")
    tnx = prices.identity("^TNX")  # 10-year * 10
    ust = round(tnx["price"] / 10, 2) if tnx.get("price") else None
    spx_tech = prices.technicals("^GSPC")
    regime = _regime_note(ust, spx, vix)
    return {
        "as_of": date.today().isoformat(),
        "ust_10y_pct": ust,
        "spx_level": spx.get("price"),
        "spx_change_1m_pct": spx.get("change_1m_pct"),
        "spx_rsi_14": spx_tech.get("rsi_14"),
        "vix": vix.get("price"),
        "regime_note": regime,
    }


def _regime_note(ust: float | None, spx: dict, vix: dict) -> str:
    parts = []
    if vix.get("price"):
        v = vix["price"]
        parts.append("vol contained" if v < 18 else "vol elevated" if v < 25 else "stressed")
    if spx.get("change_1m_pct") is not None:
        s = spx["change_1m_pct"]
        parts.append("equities up" if s > 1 else "range-bound" if abs(s) <= 1 else "equities under pressure")
    if ust is not None:
        parts.append(f"10Y at {ust:.2f}%")
    return ", ".join(parts) if parts else "—"


# ── public entry ────────────────────────────────────────────────────────────

def build_brief(ticker: str, picker_row: dict | None = None) -> dict[str, Any]:
    ident = prices.identity(ticker)
    val = prices.valuation(ticker)
    qfin = prices.quarterly_financials(ticker, n=6)
    tech = prices.technicals(ticker)
    opts = prices.options_flow(ticker)
    cons = prices.consensus(ticker)
    peers = _peers(ticker)
    own = _ownership(ticker)
    macro = _macro_context()

    return {
        "date": date.today().isoformat(),
        "ticker": ticker,
        "identity": ident,
        "valuation": val,
        "financials": qfin,
        "technicals": tech,
        "options_flow": opts,
        "consensus": cons,
        "peers": peers,
        "ownership": own,
        "macro_context": macro,
        "why_picked": _why_picked(ticker, picker_row),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
