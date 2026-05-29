"""Earnings calendar cache for portfolio tickers.

Stores both upcoming announcements (estimate only) and recently-reported ones
(with actual EPS + surprise %), keyed by the real announcement date so the
calendar can show beat/miss for the current and prior weeks.
"""
import prices
import db


def refresh_for(tickers: list[str]) -> dict:
    """Upsert recent + upcoming earnings rows for the given tickers."""
    rows: list[tuple] = []
    for ticker in tickers:
        for e in prices.earnings_dates(ticker, limit=12):
            rows.append((
                ticker, e["date"], e["eps_estimate"], e["eps_actual"],
                None, None, e["time_of_day"], e["surprise_pct"],
            ))
    db.execute_many(
        "INSERT OR REPLACE INTO earnings "
        "(ticker, report_date, eps_estimate, eps_actual, rev_estimate, rev_actual, "
        " time_of_day, surprise_pct) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        rows,
    )
    return {"stored": len(rows)}


def upcoming(days_ahead: int = 30) -> list[dict]:
    return db.query(
        "SELECT * FROM earnings WHERE report_date >= date('now') "
        "AND report_date <= date('now', ?) ORDER BY report_date ASC",
        f"+{days_ahead} days",
    )


def recent(days_back: int = 14) -> list[dict]:
    """Earnings already reported in the current/prior weeks (with beat/miss)."""
    return db.query(
        "SELECT * FROM earnings WHERE report_date <= date('now') "
        "AND report_date >= date('now', ?) AND eps_actual IS NOT NULL "
        "ORDER BY report_date DESC",
        f"-{days_back} days",
    )


def for_ticker(ticker: str) -> dict | None:
    return db.query_one(
        "SELECT * FROM earnings WHERE ticker = ? ORDER BY report_date DESC LIMIT 1", ticker
    )


def delete_for(tickers: list[str]) -> int:
    """Drop earnings rows for tickers no longer in the portfolio."""
    if not tickers:
        return 0
    placeholders = ",".join("?" for _ in tickers)
    return db.execute(f"DELETE FROM earnings WHERE ticker IN ({placeholders})", *tickers)
