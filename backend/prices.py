"""yfinance-backed price/fundamentals helpers used by the report brief.

Wrapped so the rest of the backend never imports yfinance directly. Every
function tolerates a missing or rate-limited yfinance response and returns
None / [] rather than raising — the report should still render with
"data unavailable" cells.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import yfinance as yf

from cache import cached, HOUR, DAY


def _safe(fn, default=None):
    try:
        return fn()
    except Exception:
        return default


@cached(ttl=4 * HOUR)
def identity(ticker: str) -> dict[str, Any]:
    t = yf.Ticker(ticker)
    info = _safe(lambda: t.info, {}) or {}
    hist = _safe(lambda: t.history(period="1y", auto_adjust=True))
    price = float(info.get("currentPrice") or info.get("regularMarketPrice") or 0) or None
    high_52w = float(info.get("fiftyTwoWeekHigh")) if info.get("fiftyTwoWeekHigh") else None
    low_52w = float(info.get("fiftyTwoWeekLow")) if info.get("fiftyTwoWeekLow") else None
    mcap = info.get("marketCap")
    adv_30d = info.get("averageDailyVolume10Day") or info.get("averageVolume")
    beta = info.get("beta")
    short_pct = info.get("shortPercentOfFloat")
    earnings_ts = info.get("earningsTimestamp") or info.get("earningsTimestampStart")
    next_er = (
        datetime.fromtimestamp(earnings_ts, tz=timezone.utc).date().isoformat()
        if earnings_ts else None
    )

    def pct_change(days: int) -> float | None:
        if hist is None or hist.empty or len(hist) < days + 1:
            return None
        try:
            now = float(hist["Close"].iloc[-1])
            then = float(hist["Close"].iloc[-1 - days])
            return round((now / then - 1) * 100, 2) if then else None
        except Exception:
            return None

    return {
        "price": price,
        "change_1d_pct": pct_change(1),
        "change_5d_pct": pct_change(5),
        "change_1m_pct": pct_change(21),
        "change_ytd_pct": _ytd_pct(hist),
        "high_52w": high_52w,
        "low_52w": low_52w,
        "market_cap_b": round(mcap / 1e9, 2) if mcap else None,
        "adv_30d_m": round(adv_30d * (price or 0) / 1e6, 1) if (adv_30d and price) else None,
        "beta": round(beta, 2) if beta else None,
        "short_interest_pct": round(short_pct * 100, 2) if short_pct else None,
        "next_earnings": next_er,
        "as_of": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def _ytd_pct(hist) -> float | None:
    if hist is None or hist.empty:
        return None
    try:
        year = hist.index[-1].year
        jan = hist.loc[hist.index.year == year]
        if jan.empty:
            return None
        first = float(jan["Close"].iloc[0])
        last = float(jan["Close"].iloc[-1])
        return round((last / first - 1) * 100, 2) if first else None
    except Exception:
        return None


@cached(ttl=4 * HOUR)
def valuation(ticker: str) -> dict[str, Any]:
    info = _safe(lambda: yf.Ticker(ticker).info, {}) or {}
    return {
        "pe_ttm": info.get("trailingPE"),
        "pe_fwd": info.get("forwardPE"),
        "ev_ebitda_fwd": info.get("enterpriseToEbitda"),
        "ps_ttm": info.get("priceToSalesTrailing12Months"),
        "fcf_yield_pct": None,
        "sector_pe_fwd": None,
        "dividend_yield_pct": (info.get("dividendYield") or 0) * 100 or None,
    }


@cached(ttl=DAY)
def quarterly_financials(ticker: str, n: int = 4) -> list[dict]:
    t = yf.Ticker(ticker)
    qearn = _safe(lambda: t.quarterly_income_stmt)
    if qearn is None or qearn.empty:
        return []
    out: list[dict] = []
    for col in qearn.columns[:n]:
        rev = _row(qearn, "Total Revenue", col)
        net_income = _row(qearn, "Net Income", col)
        gross = _row(qearn, "Gross Profit", col)
        op_income = _row(qearn, "Operating Income", col)
        out.append({
            "period": col.strftime("%Y-%m-%d"),
            "revenue_b": round(rev / 1e9, 2) if rev else None,
            "net_income_b": round(net_income / 1e9, 2) if net_income else None,
            "gm_pct": round(gross / rev * 100, 1) if (gross and rev) else None,
            "om_pct": round(op_income / rev * 100, 1) if (op_income and rev) else None,
        })
    # YoY rev growth
    for i, q in enumerate(out):
        if i + 4 < len(out) and out[i + 4]["revenue_b"]:
            q["rev_yoy_pct"] = round((q["revenue_b"] / out[i + 4]["revenue_b"] - 1) * 100, 1)
    return out


def _row(df, name: str, col) -> float | None:
    if name not in df.index:
        return None
    try:
        v = df.loc[name, col]
        return float(v) if v == v else None  # NaN check
    except Exception:
        return None


@cached(ttl=12 * HOUR)
def consensus(ticker: str) -> dict[str, Any]:
    info = _safe(lambda: yf.Ticker(ticker).info, {}) or {}
    return {
        "analyst_count": info.get("numberOfAnalystOpinions"),
        "mean_pt": info.get("targetMeanPrice"),
        "high_pt": info.get("targetHighPrice"),
        "low_pt": info.get("targetLowPrice"),
        "recommendation": info.get("recommendationKey"),
        "recommendation_mean": info.get("recommendationMean"),
    }


@cached(ttl=HOUR)
def options_flow(ticker: str) -> dict[str, Any]:
    t = yf.Ticker(ticker)
    expiries = _safe(lambda: t.options, [])
    if not expiries:
        return {"iv_30d_pct": None, "put_call_volume_ratio": None,
                "put_call_oi_ratio": None, "notable_strikes": []}
    chain = _safe(lambda: t.option_chain(expiries[0]))
    if chain is None:
        return {"iv_30d_pct": None, "put_call_volume_ratio": None,
                "put_call_oi_ratio": None, "notable_strikes": []}
    calls, puts = chain.calls, chain.puts
    call_vol = float(calls["volume"].fillna(0).sum())
    put_vol = float(puts["volume"].fillna(0).sum())
    call_oi = float(calls["openInterest"].fillna(0).sum())
    put_oi = float(puts["openInterest"].fillna(0).sum())
    notable: list[dict] = []
    for label, df, typ in (("call", calls, "call"), ("put", puts, "put")):
        if df.empty:
            continue
        top = df.sort_values("openInterest", ascending=False).head(2)
        for _, row in top.iterrows():
            notable.append({
                "type": typ,
                "expiry": expiries[0],
                "strike": float(row["strike"]),
                "oi": int(row["openInterest"]) if row["openInterest"] == row["openInterest"] else 0,
                "vol_today": int(row["volume"]) if row["volume"] == row["volume"] else 0,
                "iv_pct": round(float(row["impliedVolatility"]) * 100, 1) if row["impliedVolatility"] == row["impliedVolatility"] else None,
            })
    return {
        "iv_30d_pct": notable[0]["iv_pct"] if notable else None,
        "put_call_volume_ratio": round(put_vol / call_vol, 2) if call_vol else None,
        "put_call_oi_ratio": round(put_oi / call_oi, 2) if call_oi else None,
        "notable_strikes": notable,
        "front_expiry": expiries[0],
    }


@cached(ttl=4 * HOUR)
def technicals(ticker: str) -> dict[str, Any]:
    hist = _safe(lambda: yf.Ticker(ticker).history(period="1y", auto_adjust=True))
    if hist is None or hist.empty:
        return {"ma_50": None, "ma_200": None, "rsi_14": None,
                "support": [], "resistance": [], "volume_pattern": None}
    close = hist["Close"]
    ma_50 = float(close.rolling(50).mean().iloc[-1]) if len(close) >= 50 else None
    ma_200 = float(close.rolling(200).mean().iloc[-1]) if len(close) >= 200 else None

    delta = close.diff()
    up = delta.clip(lower=0).rolling(14).mean()
    down = (-delta.clip(upper=0)).rolling(14).mean()
    rs = up / down.replace(0, 1e-9)
    rsi = float((100 - 100 / (1 + rs)).iloc[-1]) if len(close) >= 14 else None

    return {
        "ma_50": round(ma_50, 2) if ma_50 else None,
        "ma_200": round(ma_200, 2) if ma_200 else None,
        "rsi_14": round(rsi, 1) if rsi else None,
        # Real support/resistance detection would need a swing-point algo.
        # Keep it pragmatic: round levels around current price.
        "support": _pivot_levels(close, above=False),
        "resistance": _pivot_levels(close, above=True),
        "volume_pattern": _volume_pattern(hist),
    }


def _pivot_levels(close, above: bool, k: int = 3) -> list[float]:
    if close.empty:
        return []
    last = float(close.iloc[-1])
    window = close.iloc[-120:]
    candidates = sorted({round(v / 5) * 5 for v in window.values})
    if above:
        return [float(v) for v in candidates if v > last][:k]
    return [float(v) for v in reversed(candidates) if v < last][:k]


def _volume_pattern(hist) -> str | None:
    if "Volume" not in hist or hist.empty:
        return None
    avg = hist["Volume"].rolling(30).mean()
    if avg.empty or avg.iloc[-1] == 0:
        return None
    recent = hist["Volume"].iloc[-10:].mean()
    ratio = recent / avg.iloc[-1]
    if ratio > 1.3:
        return "above-avg accumulation last 10 sessions"
    if ratio < 0.8:
        return "thin volume last 10 sessions"
    return "in-line volume"


@cached(ttl=12 * HOUR)
def earnings_dates(ticker: str, limit: int = 12) -> list[dict]:
    """Recent + upcoming earnings announcements with reported/estimate EPS.

    Indexed by the real announcement datetime (US/Eastern), so past rows carry
    'Reported EPS' and 'Surprise(%)' (already a percent) and future rows carry
    just the estimate. Used to populate both the upcoming calendar and the
    recently-reported (beat/miss) view.
    """
    df = _safe(lambda: yf.Ticker(ticker).get_earnings_dates(limit=limit))
    if df is None or len(df) == 0:
        return []
    cols = {c.lower(): c for c in df.columns}
    est_col = cols.get("eps estimate")
    rep_col = cols.get("reported eps")
    sur_col = cols.get("surprise(%)")
    out: list[dict] = []
    for idx, r in df.iterrows():
        dt = idx.to_pydatetime() if hasattr(idx, "to_pydatetime") else idx
        try:
            date_str = dt.date().isoformat()
            hour = dt.hour
        except Exception:
            continue
        out.append({
            "date": date_str,
            "time_of_day": "bmo" if hour < 12 else "amc",
            "eps_estimate": _f(r.get(est_col)) if est_col else None,
            "eps_actual": _f(r.get(rep_col)) if rep_col else None,
            "surprise_pct": _f(r.get(sur_col)) if sur_col else None,
        })
    return out


@cached(ttl=DAY)
def earnings_history(ticker: str, n: int = 8) -> list[dict]:
    t = yf.Ticker(ticker)
    df = _safe(lambda: t.earnings_history)
    if df is None or len(df) == 0:
        return []
    rows: list[dict] = []
    for _, r in df.head(n).iterrows():
        rows.append({
            "period": str(r.get("quarter") or ""),
            "eps_estimate": _f(r.get("epsEstimate")),
            "eps_actual": _f(r.get("epsActual")),
            "surprise_pct": _f(r.get("surprisePercent")),
        })
    return rows


def _f(v) -> float | None:
    try:
        f = float(v)
        return f if f == f else None
    except (TypeError, ValueError):
        return None
