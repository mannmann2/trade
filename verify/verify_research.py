"""Verify the research agent end-to-end with a stubbed tool loop.

Uses the Anthropic SDK with tool-use to run a small research session on NVDA.
Tools are stubbed (canned data) so this proves the loop + JSON schema works
without depending on yet-unwritten data fetchers.

Cost: small — runs on claude-haiku-4-5 with 3 tools and <2k tokens of context.
"""
import json
import os
import sys

import anthropic

MODEL = "claude-haiku-4-5"

# ── stub tool implementations ────────────────────────────────────────────────

def tool_search_web(query: str) -> str:
    return json.dumps([
        {"title": "Nvidia Q1 FY26 beats on data-center revenue", "url": "https://example.com/nvda-q1", "snippet": "NVDA reported $44B in Q1 revenue, up 69% YoY, driven by Blackwell ramp."},
        {"title": "Hyperscaler capex guides higher into 2026", "url": "https://example.com/capex", "snippet": "Combined MSFT/META/GOOG/AMZN AI capex now guiding $325B for 2026."},
        {"title": "Export control risks resurface", "url": "https://example.com/exports", "snippet": "Treasury weighing new restrictions on advanced-node sales into China."},
    ])

def tool_get_price_history(ticker: str, days: int) -> str:
    return json.dumps({
        "ticker": ticker, "days": days,
        "start_price": 138.0, "end_price": 162.5,
        "return_pct": 17.8, "volatility_pct": 38.2,
        "high": 168.1, "low": 116.5,
    })

def tool_get_recent_filings(ticker: str) -> str:
    return json.dumps([
        {"form": "10-Q", "filed": "2026-05-22", "summary": "Q1 FY26: revenue $44B, GM 75%, EPS $1.04."},
        {"form": "8-K", "filed": "2026-04-30", "summary": "Disclosed new Saudi sovereign customer for Blackwell."},
    ])

TOOLS = [
    {
        "name": "search_web",
        "description": "Search the web for recent news on a topic. Returns up to 5 results with title, url, snippet.",
        "input_schema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
    },
    {
        "name": "get_price_history",
        "description": "Get price summary (start/end price, return%, volatility, high, low) for a ticker over the last N days.",
        "input_schema": {"type": "object", "properties": {"ticker": {"type": "string"}, "days": {"type": "integer"}}, "required": ["ticker", "days"]},
    },
    {
        "name": "get_recent_filings",
        "description": "Get recent SEC filings (10-Q, 10-K, 8-K) for a ticker with one-line summaries.",
        "input_schema": {"type": "object", "properties": {"ticker": {"type": "string"}}, "required": ["ticker"]},
    },
]

TOOL_IMPL = {
    "search_web": lambda inp: tool_search_web(inp["query"]),
    "get_price_history": lambda inp: tool_get_price_history(inp["ticker"], inp["days"]),
    "get_recent_filings": lambda inp: tool_get_recent_filings(inp["ticker"]),
}

SYSTEM = """You are an equity research analyst. You write tight, citation-bearing analysis for a personal trading dashboard. Every factual claim must trace to a tool result. No hedging language unless you state the reason for the hedge.

When you have enough information, output a final message containing ONLY a JSON object matching this schema (no prose, no markdown fence):
{
  "ticker": str,
  "thesis": str,                  // one paragraph
  "bull_case": [str, ...],        // 3-5 bullets
  "bear_case": [str, ...],        // 3-5 bullets
  "key_risks": [str, ...],
  "horizon": "swing" | "3mo" | "12mo+",
  "conviction": int (1-5),
  "sources": [{"title": str, "url": str}]
}"""

BRIEF = """Today's pick: NVDA (Nvidia).

Why surfaced: 4 House members (3 R, 1 D) disclosed NVDA buys in the last 14 days, with a median trade size of $50-100k. One trade is from a member of the House Financial Services Committee.

Use your tools to gather context, then produce the final JSON."""


def run():
    client = anthropic.Anthropic()
    messages = [{"role": "user", "content": BRIEF}]
    total_in = total_out = 0
    turns = 0
    max_turns = 8

    while turns < max_turns:
        turns += 1
        resp = client.messages.create(
            model=MODEL,
            max_tokens=2000,
            system=SYSTEM,
            tools=TOOLS,
            messages=messages,
        )
        total_in += resp.usage.input_tokens
        total_out += resp.usage.output_tokens
        print(f"  turn {turns}: stop_reason={resp.stop_reason}  in={resp.usage.input_tokens} out={resp.usage.output_tokens}")

        if resp.stop_reason == "tool_use":
            tool_results = []
            for block in resp.content:
                if block.type == "tool_use":
                    print(f"    → tool: {block.name}({json.dumps(block.input)[:80]})")
                    result = TOOL_IMPL[block.name](block.input)
                    tool_results.append({"type": "tool_result", "tool_use_id": block.id, "content": result})
            messages.append({"role": "assistant", "content": resp.content})
            messages.append({"role": "user", "content": tool_results})
            continue

        # end_turn — parse final JSON
        final_text = "".join(b.text for b in resp.content if b.type == "text").strip()
        print(f"\nFinal output ({len(final_text)} chars):\n{final_text}\n")
        try:
            parsed = json.loads(final_text)
            print("JSON parse: OK")
            print(f"  ticker={parsed.get('ticker')}  horizon={parsed.get('horizon')}  conviction={parsed.get('conviction')}")
            print(f"  bull_case items={len(parsed.get('bull_case',[]))}  bear_case items={len(parsed.get('bear_case',[]))}  sources={len(parsed.get('sources',[]))}")
        except json.JSONDecodeError as e:
            print(f"JSON parse FAILED: {e}")
        break
    else:
        print(f"hit max_turns ({max_turns}) without end_turn")

    # cost estimate — Haiku 4.5: $1/MTok in, $5/MTok out
    cost = (total_in * 1.0 + total_out * 5.0) / 1_000_000
    print(f"\nTotals: turns={turns}  input_tokens={total_in}  output_tokens={total_out}  est_cost=${cost:.4f}")


if __name__ == "__main__":
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY not set")
    run()
