"""The research agent loop.

Architecture:
  1. picker.pick() selects a ticker (deterministic, DB-driven).
  2. brief.build_brief() computes all numerical sections.
  3. This module passes the brief into Claude with the three search tools
     plus the `submit_report` tool whose input_schema enforces the final
     report shape. The model is forced to terminate by calling submit_report.
  4. The merged report (brief + submit_report.input) is persisted in
     research_days.report_json.
"""
from __future__ import annotations

import json
import time
from datetime import date
from typing import Any

import anthropic

import db
from config import RESEARCH_MODEL_DAILY, RESEARCH_MODEL_ONDEMAND
from . import brief as brief_mod
from . import picker
from . import tools as tool_mod

MAX_TURNS = 12

# Anthropic server-side web search. The model runs it natively (no client
# round-trip), replacing the old DuckDuckGo HTML scrape.
WEB_SEARCH_TOOL = {"type": "web_search_20250305", "name": "web_search", "max_uses": 6}

# Extended-thinking budget for the on-demand (Opus) path. max_tokens must
# exceed this, so it is bumped when thinking is enabled.
THINKING_BUDGET = 8000

SYSTEM = """You are an equity research analyst writing a single-name daily note for a personal trading dashboard.

You receive a structured `BRIEF` containing pre-computed market data (price, valuation, financials, peers, ownership, options flow, consensus, macro context, and the politician-trade signal that surfaced this name). You must NOT invent or contradict any number in the brief — quote the brief's figures verbatim when relevant.

Your job is the qualitative work:
  • A 2-3 sentence snapshot of what specifically changed today.
  • A 3-5 sentence investment thesis.
  • 3-5 thesis pillars — each a titled paragraph with the load-bearing argument.
  • Bull, base, and bear scenarios with PT, return %, probability %, and 2-5 "must be true" conditions per scenario. Probabilities must sum to 100.
  • A catalyst list with dates where possible.
  • A named risk list with probability × impact, plus mitigants where they exist.
  • A news synthesis: pull recent items via the news tools, distill to ≤12 entries with one-line TLDRs and sentiment tags.
  • A flags list for any material regulatory / litigation / governance issues found in recent filings or news.
  • Horizon views — separate swing (1-2 weeks), 3-month, and 12-month+ recommendations with entry/stop/target where appropriate.
  • A numbered sources list. Every citation in a pillar or flag references a source by its integer `n`.

Tool use:
  • web_search for news, regulatory context, analyst commentary. It returns cited sources — prefer it for anything you need to attribute.
  • get_recent_filings to verify 8-K disclosures or pull the latest 10-Q context.
  • get_ticker_news for fast ticker-specific news flow.

Conclude by calling `submit_report` exactly once with the structured payload. Do not output narrative text outside of that tool call."""


def _run_loop(
    client: anthropic.Anthropic, model: str, brief: dict[str, Any], thinking: bool = False
) -> dict[str, Any]:
    # The brief is large and re-sent every turn; cache it along with the
    # system prompt and tool definitions so only the growing tail of
    # tool-result messages is billed at full input rate after turn 1.
    messages: list[dict] = [{
        "role": "user",
        "content": [{
            "type": "text",
            "text": f"BRIEF:\n{json.dumps(brief, default=str, indent=2)}",
            "cache_control": {"type": "ephemeral"},
        }],
    }]
    system = [{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}]
    all_tools = [WEB_SEARCH_TOOL, *tool_mod.TOOL_DEFS, tool_mod.SUBMIT_REPORT_TOOL]
    # Cache the whole tool-definition prefix via a breakpoint on the last tool.
    all_tools[-1] = {**all_tools[-1], "cache_control": {"type": "ephemeral"}}

    create_kwargs: dict[str, Any] = {}
    if thinking:
        create_kwargs["thinking"] = {"type": "enabled", "budget_tokens": THINKING_BUDGET}
        max_tokens = THINKING_BUDGET + 8000
    else:
        max_tokens = 4000

    tokens_in = tokens_out = tool_calls = 0
    cache_create = cache_read = 0
    submitted: dict | None = None

    for _ in range(MAX_TURNS):
        resp = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            system=system,
            tools=all_tools,
            messages=messages,
            **create_kwargs,
        )
        tokens_in += resp.usage.input_tokens
        tokens_out += resp.usage.output_tokens
        cache_create += getattr(resp.usage, "cache_creation_input_tokens", 0) or 0
        cache_read += getattr(resp.usage, "cache_read_input_tokens", 0) or 0

        if resp.stop_reason == "tool_use":
            tool_results = []
            for block in resp.content:
                if block.type != "tool_use":
                    continue
                tool_calls += 1
                if block.name == "submit_report":
                    submitted = block.input
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": "ok",
                    })
                    continue
                fn = tool_mod.TOOL_IMPL.get(block.name)
                if fn is None:
                    result = {"error": f"unknown tool: {block.name}"}
                else:
                    try:
                        result = fn(block.input)
                    except Exception as e:
                        result = {"error": f"{type(e).__name__}: {e}"}
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": json.dumps(result)[:60_000],
                })
            messages.append({"role": "assistant", "content": resp.content})
            messages.append({"role": "user", "content": tool_results})
            if submitted is not None:
                break
            continue

        # end_turn without submit_report — force one more attempt
        messages.append({"role": "assistant", "content": resp.content})
        messages.append({
            "role": "user",
            "content": "You finished without calling submit_report. Call it now with the full report.",
        })

    cost = _cost(model, tokens_in, tokens_out, cache_create, cache_read)
    return {
        "report": submitted,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "tool_calls": tool_calls,
        "cost_usd": cost,
        "model": model,
    }


def _cost(model: str, t_in: int, t_out: int, cache_create: int = 0, cache_read: int = 0) -> float:
    # rough per-MTok estimates; tighten when actual pricing flips
    rates = {
        "claude-opus-4-7":   (15.0, 75.0),
        "claude-sonnet-4-6": (3.0, 15.0),
        "claude-haiku-4-5":  (1.0,  5.0),
    }
    in_rate, out_rate = rates.get(model, (3.0, 15.0))
    # Cache writes bill at 1.25×, cache reads at 0.1× the base input rate.
    total = (
        t_in * in_rate
        + cache_create * in_rate * 1.25
        + cache_read * in_rate * 0.1
        + t_out * out_rate
    )
    return round(total / 1_000_000, 4)


def run_for_today(
    model: str | None = None,
    force_ticker: str | None = None,
    thinking: bool = False,
    report_date: str | None = None,
) -> dict[str, Any]:
    """Run the full research pipeline for a given day (defaults to today).

    `force_ticker` bypasses the picker for ad-hoc reruns. Without it the picker
    selects the next-best name not already covered, so calling this repeatedly
    in a day fills the day with additional names rather than re-running one.
    """
    today = report_date or date.today().isoformat()

    picker_row = None
    if force_ticker:
        ticker = force_ticker.upper()
    else:
        picker_row = picker.pick()
        if not picker_row:
            return {"error": "no eligible ticker from picker"}
        ticker = picker_row["ticker"]

    db.execute(
        "INSERT OR REPLACE INTO research_days (date, ticker, status) VALUES (?, ?, 'pending')",
        today, ticker,
    )

    brief = brief_mod.build_brief(ticker, picker_row)
    model = model or RESEARCH_MODEL_DAILY
    client = anthropic.Anthropic()

    try:
        result = _run_loop(client, model, brief, thinking=thinking)
    except Exception as e:
        db.execute(
            "UPDATE research_days SET status = 'failed', error = ? WHERE date = ? AND ticker = ?",
            f"{type(e).__name__}: {e}", today, ticker,
        )
        raise

    if not result.get("report"):
        db.execute(
            "UPDATE research_days SET status = 'failed', "
            "error = 'agent did not submit_report' WHERE date = ? AND ticker = ?",
            today, ticker,
        )
        return {"error": "agent did not submit_report", **result}

    merged = {**brief, **result["report"]}
    db.execute(
        "UPDATE research_days SET "
        "  status = 'ready', report_json = ?, model = ?, "
        "  cost_usd = ?, tokens_in = ?, tokens_out = ?, tool_calls = ? "
        "WHERE date = ? AND ticker = ?",
        db.jdump(merged), result["model"],
        result["cost_usd"], result["tokens_in"], result["tokens_out"], result["tool_calls"],
        today, ticker,
    )
    return {
        "date": today, "ticker": ticker,
        "model": result["model"], "cost_usd": result["cost_usd"],
        "tokens_in": result["tokens_in"], "tokens_out": result["tokens_out"],
        "tool_calls": result["tool_calls"],
    }


def regenerate(date_str: str, ticker: str, model: str | None = None) -> dict[str, Any]:
    """Regenerate an existing report in place (on-demand Opus rerun with
    extended thinking)."""
    row = db.query_one(
        "SELECT ticker FROM research_days WHERE date = ? AND ticker = ?", date_str, ticker
    )
    if not row:
        return {"error": "no report for that date/ticker"}
    db.execute("DELETE FROM research_days WHERE date = ? AND ticker = ?", date_str, ticker)
    return run_for_today(
        model=model or RESEARCH_MODEL_ONDEMAND,
        force_ticker=ticker,
        thinking=True,
        report_date=date_str,
    )


def get_day(date_str: str, ticker: str | None = None) -> dict | None:
    if ticker:
        row = db.query_one(
            "SELECT * FROM research_days WHERE date = ? AND ticker = ?", date_str, ticker
        )
    else:
        # No ticker given: prefer a ready report, newest first.
        row = db.query_one(
            "SELECT * FROM research_days WHERE date = ? "
            "ORDER BY (status = 'ready') DESC, generated_at DESC LIMIT 1",
            date_str,
        )
    if not row:
        return None
    report = db.jload(row.pop("report_json"))
    if report:
        report["stance_drift"] = _stance_drift(row["date"], row["ticker"], report)
    row["report"] = report
    return row


def _stance_drift(date_str: str, ticker: str, report: dict) -> dict | None:
    """Compare this report's stance against the most recent prior ready report
    for the same ticker. Computed on read — no extra API cost."""
    cur = report.get("stance") or {}
    if not cur:
        return None
    prev = db.query_one(
        "SELECT date, report_json FROM research_days "
        "WHERE ticker = ? AND date < ? AND status = 'ready' "
        "ORDER BY date DESC LIMIT 1",
        ticker, date_str,
    )
    if not prev:
        return None
    prev_stance = (db.jload(prev["report_json"]) or {}).get("stance") or {}
    if not prev_stance:
        return None
    cur_pt, prev_pt = cur.get("price_target_12m"), prev_stance.get("price_target_12m")
    cur_conv, prev_conv = cur.get("conviction"), prev_stance.get("conviction")
    return {
        "prev_date": prev["date"],
        "prev_rating": prev_stance.get("rating"),
        "rating_changed": prev_stance.get("rating") != cur.get("rating"),
        "prev_conviction": prev_conv,
        "conviction_delta": (cur_conv - prev_conv)
            if (cur_conv is not None and prev_conv is not None) else None,
        "prev_pt_12m": prev_pt,
        "pt_change_pct": round((cur_pt / prev_pt - 1) * 100, 1)
            if (cur_pt and prev_pt) else None,
    }


def list_days(limit: int = 90) -> list[dict]:
    return db.query(
        "SELECT date, ticker, status, model, cost_usd, generated_at "
        "FROM research_days ORDER BY date DESC LIMIT ?", limit,
    )
