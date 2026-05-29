"""Deterministic ticker picker for the daily research run.

Scores recent legislator trades and picks the highest-scoring ticker that
hasn't been covered in the last N days. Output is deterministic given the
same DB state, so a re-run of the cron on the same day picks the same name.
"""
from __future__ import annotations

from datetime import date, timedelta
from math import exp

import cache
import db

SIZE_WEIGHTS = {
    "1K–15K": 1.0,
    "15K–50K": 1.0,
    "50K–100K": 1.5,
    "100K–250K": 1.7,
    "250K–500K": 1.8,
    "500K–1M": 2.0,
    "1M–5M": 2.3,
    "5M+": 2.5,
}

# Loose committee → sector keywords. Used to up-weight a trade when the
# legislator sits on a committee whose remit overlaps with the ticker's sector.
COMMITTEE_SECTOR_HINTS = {
    "Armed Services":         ["aerospace", "defense"],
    "Energy":                 ["energy", "oil", "gas", "utilit"],
    "Financial Services":     ["financ", "bank", "insur"],
    "Health":                 ["health", "pharma", "biotech", "medical"],
    "Agriculture":            ["agri", "food"],
    "Transportation":         ["airline", "transport", "rail", "auto"],
    "Science":                ["technolog", "semic", "internet", "software"],
    "Commerce":               ["technolog", "semic", "internet", "telecom"],
    "Intelligence":           ["defense", "cyber", "technolog"],
}


def _size_weight(amount_range: str | None) -> float:
    if not amount_range:
        return 1.0
    return SIZE_WEIGHTS.get(amount_range, 1.0)


def _recency_decay(traded_date: str | None, today: date) -> float:
    if not traded_date:
        return 0.0
    try:
        d = date.fromisoformat(traded_date)
    except ValueError:
        return 0.0
    days = max((today - d).days, 0)
    return exp(-days / 14.0)


def _side_weight(side: str | None) -> float:
    return {"buy": 1.0, "sell": -0.5, "exchange": 0.2}.get(side or "", 0.0)


def _committee_relevance(bioguide_id: str | None, sector: str | None) -> float:
    if not bioguide_id or not sector:
        return 1.0
    sector_l = sector.lower()
    committees = db.query(
        "SELECT committee FROM legislator_committees WHERE bioguide_id = ?",
        bioguide_id,
    )
    for c in committees:
        for key, hints in COMMITTEE_SECTOR_HINTS.items():
            if key.lower() in c["committee"].lower():
                if any(h in sector_l for h in hints):
                    return 2.0
    return 1.0


@cache.cached(ttl=7 * cache.DAY, namespace="sector_for")
def _sector_for(ticker: str) -> str | None:
    """Best-effort sector lookup. Avoids importing yfinance at module load.

    Cached for a week — a ticker's sector effectively never changes, and this
    is called once per candidate ticker on every picker run.
    """
    try:
        import yfinance as yf  # local import; some envs may be offline at test time
        info = yf.Ticker(ticker).info or {}
        return info.get("sector") or info.get("industry")
    except Exception:
        return None


def score_tickers(window_days: int = 30, today: date | None = None) -> list[dict]:
    today = today or date.today()
    trades = db.query("""
        SELECT id, bioguide_id, ticker, side, traded_date, amount_range, party
        FROM legislator_trades
        WHERE ticker IS NOT NULL
          AND published_date >= date('now', ?)
    """, f"-{window_days} days")

    by_ticker: dict[str, dict] = {}
    for t in trades:
        sector = by_ticker.setdefault(t["ticker"], {"ticker": t["ticker"], "sector": None,
                                                    "raw_score": 0.0, "buys": 0, "sells": 0,
                                                    "parties": set(), "legislators": set(),
                                                    "trades": []})
        if sector["sector"] is None:
            sector["sector"] = _sector_for(t["ticker"])
        decay = _recency_decay(t["traded_date"], today)
        if decay == 0:
            continue
        weight = (
            _side_weight(t["side"])
            * decay
            * _size_weight(t["amount_range"])
            * _committee_relevance(t["bioguide_id"], sector["sector"])
        )
        sector["raw_score"] += weight
        if t["side"] == "buy":
            sector["buys"] += 1
        elif t["side"] == "sell":
            sector["sells"] += 1
        if t["party"]:
            sector["parties"].add(t["party"])
        if t["bioguide_id"]:
            sector["legislators"].add(t["bioguide_id"])
        sector["trades"].append(t["id"])

    scored: list[dict] = []
    for s in by_ticker.values():
        # Bipartisan bonus
        bipartisan = 1.25 if len(s["parties"]) >= 2 else 1.0
        s["score"] = round(s["raw_score"] * bipartisan, 2)
        s["legislators_count"] = len(s["legislators"])
        s["parties"] = sorted(s["parties"])
        scored.append(s)

    scored.sort(key=lambda r: r["score"], reverse=True)
    return scored


def already_covered(ticker: str, lookback_days: int = 14) -> bool:
    row = db.query_one(
        "SELECT 1 FROM research_days "
        "WHERE ticker = ? AND status = 'ready' AND date >= date('now', ?)",
        ticker, f"-{lookback_days} days",
    )
    return row is not None


def pick(today: date | None = None, window_days: int = 30, lookback_days: int = 14) -> dict | None:
    for s in score_tickers(window_days=window_days, today=today):
        if s["score"] <= 0:
            continue
        if already_covered(s["ticker"], lookback_days=lookback_days):
            continue
        return s
    return None
