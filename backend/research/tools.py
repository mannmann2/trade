"""Tools the research agent can call during the loop.

The agent's deterministic data (prices, financials, peers, ownership, options,
consensus, macro) is already in the brief. General web search is handled by
Anthropic's native server-side `web_search` tool (wired in agent.py). These
client tools cover the things that tool can't: recent SEC filings and fast
ticker-specific news flow.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

import cache

UA = "trade-dash/0.1 armanmann2@gmail.com"


# ── tool: get_recent_filings ────────────────────────────────────────────────

def get_recent_filings(ticker: str, days: int = 90, max_results: int = 10) -> list[dict]:
    """Pull recent EDGAR filings (10-K/Q, 8-K, S-1, etc.) for a ticker.

    Resolves ticker -> CIK via SEC company_tickers.json (cached in /tmp).
    """
    cik = _ticker_to_cik(ticker)
    if not cik:
        return [{"error": f"could not resolve CIK for {ticker}"}]
    url = f"https://data.sec.gov/submissions/CIK{cik}.json"
    r = httpx.get(url, headers={"User-Agent": UA}, timeout=20)
    if r.status_code != 200:
        return [{"error": f"http {r.status_code}"}]
    data = r.json()
    recent = data.get("filings", {}).get("recent", {})
    forms = recent.get("form", [])
    dates = recent.get("filingDate", [])
    accs = recent.get("accessionNumber", [])
    primary_docs = recent.get("primaryDocument", [])
    cutoff = (datetime.now(timezone.utc).date() - timedelta(days=days)).isoformat()
    out: list[dict] = []
    for form, d, acc, doc in zip(forms, dates, accs, primary_docs):
        if d < cutoff:
            break
        out.append({
            "form": form,
            "filed": d,
            "accession": acc,
            "url": f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-','')}/{doc}",
        })
        if len(out) >= max_results:
            break
    return out


_CIK_CACHE: dict[str, str] | None = None


def _ticker_to_cik(ticker: str) -> str | None:
    global _CIK_CACHE
    if _CIK_CACHE is None:
        try:
            r = httpx.get(
                "https://www.sec.gov/files/company_tickers.json",
                headers={"User-Agent": UA}, timeout=20,
            )
            r.raise_for_status()
            data = r.json()
            _CIK_CACHE = {v["ticker"].upper(): str(v["cik_str"]).zfill(10) for v in data.values()}
        except Exception:
            _CIK_CACHE = {}
    return _CIK_CACHE.get(ticker.upper())


# ── tool: get_ticker_news (yfinance) ────────────────────────────────────────

@cache.cached(ttl=30 * cache.MINUTE, namespace="ticker_news")
def get_ticker_news(ticker: str, max_results: int = 8) -> list[dict]:
    try:
        import yfinance as yf
        items = yf.Ticker(ticker).news or []
    except Exception as e:
        return [{"error": str(e)}]
    out = []
    for it in items[:max_results]:
        out.append({
            "title": it.get("title", ""),
            "url": it.get("link", ""),
            "publisher": it.get("publisher", ""),
            "published": datetime.fromtimestamp(it["providerPublishTime"], tz=timezone.utc).date().isoformat() if it.get("providerPublishTime") else None,
            "summary": (it.get("summary") or "")[:400],
        })
    return out


# ── tool schemas for the Anthropic SDK ──────────────────────────────────────

TOOL_DEFS = [
    {
        "name": "get_recent_filings",
        "description": (
            "Get recent SEC filings (10-K, 10-Q, 8-K, S-1, etc.) for a US-listed ticker. "
            "Use to verify material events, find the latest 10-Q for fresh financial detail, "
            "or look up an 8-K disclosure mentioned in the news."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "ticker": {"type": "string"},
                "days": {"type": "integer", "default": 90},
                "max_results": {"type": "integer", "default": 10},
            },
            "required": ["ticker"],
        },
    },
    {
        "name": "get_ticker_news",
        "description": (
            "Pull the latest news headlines for a specific ticker via Yahoo Finance. "
            "Cheaper than search_web for ticker-specific news flow."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "ticker": {"type": "string"},
                "max_results": {"type": "integer", "default": 8},
            },
            "required": ["ticker"],
        },
    },
]


TOOL_IMPL = {
    "get_recent_filings": lambda inp: get_recent_filings(
        inp["ticker"], inp.get("days", 90), inp.get("max_results", 10)
    ),
    "get_ticker_news": lambda inp: get_ticker_news(inp["ticker"], inp.get("max_results", 8)),
}


# ── submit_report: the schema-enforced final-answer tool ────────────────────

SUBMIT_REPORT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["snapshot", "stance", "thesis", "thesis_pillars", "scenarios",
                 "catalysts", "risks", "news", "flags", "horizon_views", "sources"],
    "properties": {
        "snapshot": {
            "type": "string",
            "description": "≤60 words: what specifically changed today.",
        },
        "stance": {
            "type": "object",
            "required": ["rating", "horizon", "conviction", "price_target_12m", "one_line"],
            "properties": {
                "rating": {"enum": ["overweight", "neutral", "underweight"]},
                "horizon": {"enum": ["swing", "3mo", "12mo+"]},
                "conviction": {"type": "integer", "minimum": 1, "maximum": 5},
                "price_target_12m": {"type": "number"},
                "one_line": {"type": "string"},
            },
        },
        "thesis": {"type": "string", "description": "3–5 sentence lead paragraph."},
        "thesis_pillars": {
            "type": "array", "minItems": 3, "maxItems": 5,
            "items": {
                "type": "object",
                "required": ["title", "body"],
                "properties": {
                    "title": {"type": "string"},
                    "body":  {"type": "string"},
                    "citations": {"type": "array", "items": {"type": "integer"}},
                },
            },
        },
        "scenarios": {
            "type": "object",
            "required": ["bull", "base", "bear"],
            "properties": {
                "bull": _scenario_schema(),
                "base": _scenario_schema(),
                "bear": _scenario_schema(),
            } if False else {  # placeholder; replaced below
                "bull": {}, "base": {}, "bear": {}
            },
        },
        "catalysts": {
            "type": "array", "minItems": 1, "maxItems": 8,
            "items": {
                "type": "object",
                "required": ["title", "impact"],
                "properties": {
                    "date":   {"type": "string", "description": "YYYY-MM-DD or 'TBD'"},
                    "type":   {"enum": ["earnings", "regulatory", "product", "macro", "event"]},
                    "title":  {"type": "string"},
                    "impact": {"enum": ["low", "medium", "high"]},
                    "notes":  {"type": "string"},
                },
            },
        },
        "risks": {
            "type": "array", "minItems": 2, "maxItems": 8,
            "items": {
                "type": "object",
                "required": ["risk", "probability", "impact"],
                "properties": {
                    "risk":        {"type": "string"},
                    "probability": {"enum": ["low", "medium", "high"]},
                    "impact":      {"enum": ["low", "medium", "high"]},
                    "mitigant":    {"type": "string"},
                },
            },
        },
        "news": {
            "type": "array", "minItems": 0, "maxItems": 12,
            "items": {
                "type": "object",
                "required": ["date", "headline", "sentiment"],
                "properties": {
                    "date":      {"type": "string"},
                    "headline":  {"type": "string"},
                    "source":    {"type": "string"},
                    "url":       {"type": "string"},
                    "sentiment": {"enum": ["positive", "neutral", "negative"]},
                    "tldr":      {"type": "string"},
                },
            },
        },
        "flags": {
            "type": "array", "minItems": 0, "maxItems": 6,
            "items": {
                "type": "object",
                "required": ["type", "severity", "summary"],
                "properties": {
                    "type":     {"enum": ["regulatory", "litigation", "esg", "governance", "other"]},
                    "severity": {"enum": ["low", "medium", "high"]},
                    "summary":  {"type": "string"},
                    "citations": {"type": "array", "items": {"type": "integer"}},
                },
            },
        },
        "horizon_views": {
            "type": "object",
            "required": ["swing", "three_month", "twelve_month"],
            "properties": {
                "swing": _horizon_schema(),
                "three_month": _horizon_schema(),
                "twelve_month": _horizon_schema(),
            } if False else {"swing": {}, "three_month": {}, "twelve_month": {}},
        },
        "sources": {
            "type": "array", "minItems": 3,
            "items": {
                "type": "object",
                "required": ["n", "title", "url"],
                "properties": {
                    "n":     {"type": "integer"},
                    "title": {"type": "string"},
                    "url":   {"type": "string"},
                },
            },
        },
    },
}


def _scenario_schema() -> dict:
    return {
        "type": "object",
        "required": ["price_target", "return_pct", "probability_pct", "must_be_true"],
        "properties": {
            "price_target":    {"type": "number"},
            "return_pct":      {"type": "number"},
            "probability_pct": {"type": "integer", "minimum": 0, "maximum": 100},
            "must_be_true":    {"type": "array", "items": {"type": "string"}, "minItems": 2, "maxItems": 5},
        },
    }


def _horizon_schema() -> dict:
    return {
        "type": "object",
        "required": ["view", "notes"],
        "properties": {
            "view":       {"enum": ["constructive", "neutral", "cautious"]},
            "notes":      {"type": "string"},
            "entry":      {"type": "number"},
            "entry_zone": {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 2},
            "stop":       {"type": "number"},
            "target":     {"type": "number"},
        },
    }


# Patch in the real schemas (we couldn't reference functions in literal dict)
SUBMIT_REPORT_SCHEMA["properties"]["scenarios"]["properties"] = {
    "bull": _scenario_schema(), "base": _scenario_schema(), "bear": _scenario_schema(),
}
SUBMIT_REPORT_SCHEMA["properties"]["horizon_views"]["properties"] = {
    "swing": _horizon_schema(),
    "three_month": _horizon_schema(),
    "twelve_month": _horizon_schema(),
}


SUBMIT_REPORT_TOOL = {
    "name": "submit_report",
    "description": (
        "Submit the final research report. Call this exactly once when your analysis is complete. "
        "Every input field is required unless explicitly marked optional. Use the numerical data "
        "from the brief — do not invent figures. Cite sources by their integer `n` in citations arrays."
    ),
    "input_schema": SUBMIT_REPORT_SCHEMA,
}
