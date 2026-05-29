# trade-dash — Plan

A personal trading dashboard built around five capabilities:

1. Trading 212 portfolio + order placement
2. Earnings calendar for portfolio tickers
3. Politician PTR tracking (House + Senate) augmented with party / committee / role metadata
4. Hedge fund 13F tracking for tech/AI-tilted managers
5. Daily AI-generated single-name research report, seeded from politician disclosures, with a permanent historical archive

Constraint: keep it simple. Best practices, no premature abstraction. Code lives in `/root/trade/`.

---

## Stack (decided)

- **Backend**: FastAPI + SQLite (plain `sqlite3`, no ORM). One module per integration.
- **Scheduler**: APScheduler, in-process, daily + hourly + weekly jobs.
- **Research agent**: Anthropic Messages API with tool use. Schema-anchored output via a `submit_report` tool. NOT `claude-agent-sdk` — that wraps Claude Code CLI and is the wrong primitive for a server-side analytic agent. Sonnet 4.6 daily, Opus 4.7 on-demand regenerate.
- **Frontend**: SvelteKit + Tailwind. Design template borrows the *layout grammar* of `/root/dash/dash` (vanilla HTML/CSS/JS reference) but swaps the palette/typography for a research-terminal feel.
- **Charts**: uPlot for sparklines and dense time-series. Chart.js if anything more involved is needed.

### Design tokens (final)

```
--paper:    #0d1117   (near-black, terminal feel)
--paper-2:  #161b22
--ink:      #e6edf3
--ink-2:    #9ca3af
--accent:   #4f8cff   (steel blue — replaces dash's lime)
--positive: #22c55e
--negative: #ef4444
Fonts: "Inter" body, "JetBrains Mono" numerics (tabular-nums), "Instrument Serif" page titles
```

---

## Project layout

```
/root/trade/
├── PLAN.md                  ← this file
├── reference/               ← preserved originals (do not edit)
│   ├── 7_T212_Debug.py      Streamlit page from prior dashboard
│   └── client.py            HTTP helpers, T212 routes including t212_get/post/delete
├── verify/                  ← throwaway data-source verification scripts
│   ├── verify_ptr.py        Capitol Trades scrape proof
│   ├── verify_13f.py        EDGAR XML + OpenFIGI proof
│   └── verify_research.py   Agent loop + JSON schema proof (code-reviewed only)
└── backend/
    ├── main.py              FastAPI app + lifespan + CORS + router wiring
    ├── config.py            env loading via python-dotenv
    ├── db.py                sqlite3 connection, full schema, query helpers
    ├── auth.py              password → token, FastAPI dependency
    ├── t212.py              read/write wrapper with full audit log
    ├── prices.py            yfinance: identity / valuation / financials /
    │                        technicals / options_flow / consensus /
    │                        earnings_history
    ├── earnings.py          earnings calendar refresh + queries
    ├── congress.py          Capitol Trades scrape + legislator/committee
    │                        YAML ingest + bioguide_id backfill +
    │                        ticker aggregate
    ├── cusip_lookup.py      CUSIP → ticker, sqlite-cached, OpenFIGI-backed
    ├── funds_13f.py         EDGAR 13F-HR ingest + diff (added/exited/inc/dec)
    │                        + per-ticker cross-fund consensus
    ├── research/
    │   ├── picker.py        deterministic scoring; bipartisan bonus;
    │   │                    committee-relevance map; 14d no-repeat lookback
    │   ├── brief.py         pre-computes ALL numerical/structural sections
    │   ├── tools.py         search_web / get_recent_filings /
    │   │                    get_ticker_news + submit_report schema (FULL)
    │   └── agent.py         Anthropic tool-use loop, schema enforcement,
    │                        persistence, cost accounting
    ├── routes/              thin FastAPI routers per module
    │   ├── auth_routes.py
    │   ├── t212_routes.py
    │   ├── congress_routes.py
    │   ├── funds_routes.py
    │   ├── earnings_routes.py
    │   └── research_routes.py
    ├── scheduler.py         APScheduler jobs
    ├── requirements.txt
    ├── .env.example
    └── README.md            setup + first-run curl recipe + module map
```

---

## Data sources (all verified working unless noted)

| Capability       | Source                                                | Status         |
|------------------|-------------------------------------------------------|----------------|
| T212 trades      | Trading 212 Public API v0 (demo + live hosts)         | trusted (ref/) |
| Earnings         | yfinance                                              | wired          |
| Price / fundamentals / options / consensus / technicals | yfinance     | wired          |
| Politician PTRs  | capitoltrades.com (scrape; House + Senate aggregated) | verified ✓     |
| Politician meta  | `unitedstates/congress-legislators` YAML (party/state/committees/leadership) | wired (needs pyyaml) |
| 13F filings      | SEC EDGAR `/cgi-bin/browse-edgar` + `infotable.xml`   | verified ✓     |
| CUSIP → ticker   | OpenFIGI (free tier: 10 jobs/req, 25 req/min)         | verified ✓     |
| Macro context    | yfinance for `^GSPC`, `^VIX`, `^TNX`                  | wired          |
| News             | DuckDuckGo HTML + yfinance Ticker.news                | wired (agent tool) |
| SEC recent filings | SEC submissions JSON API (ticker → CIK cache)       | wired (agent tool) |

### Caveats from verification

- Capitol Trades: ~39% of disclosed rows have no ticker (bonds, mutual funds, foreign issuers). UI should label those as "non-stock asset" rather than dropping them.
- 13F median disclosure lag is 45 days; PTR median lag in our sample was 17 days, max 23. Surface the lag prominently — never treat either signal as real-time.
- OpenFIGI free tier resolves ~80% of CUSIPs cleanly. Foreign ADRs occasionally miss; backfill with a small `cusip_ticker` manual-override path (already in schema).

---

## Schema (SQLite, 13 tables)

All tables created idempotently in `db.py::SCHEMA`. Highlights:

- `auth_tokens(token, created_at)`
- `t212_orders(id, env, ticker, side, quantity, limit_price, status, response, created_at)` — every demo/live order logged, including rejections
- `t212_positions_cache(env, payload, updated_at)` — single row per env, refreshed on read
- `earnings(ticker, report_date, eps_est, eps_actual, rev_est, rev_actual, time_of_day)`
- `legislators(bioguide_id PK, full_name, chamber, party, state, district, leadership_role, photo_url)`
- `legislator_committees(bioguide_id, congress, committee, role)`
- `legislator_trades(id PK, bioguide_id, full_name, party, chamber, state, ticker, exchange, company, side, traded_date, published_date, filed_lag_days, amount_range, price, owner, asset_type, source_url, ingested_at)` — `id` = sha1(name|ticker|traded|published)[:20]
- `funds(cik PK, name, category)` — curated list of tech/AI-tilted managers
- `fund_holdings(cik, quarter, cusip, ticker, name, shares, value_usd)` — composite PK
- `fund_filings(cik, quarter, accession, filed_at, period_of_report)`
- `cusip_ticker(cusip PK, ticker, name, source, resolved_at)` — source ∈ {openfigi, manual, failed}
- `research_days(date PK, ticker, status, report_json, model, cost_usd, tokens_in, tokens_out, tool_calls, error, generated_at)` — full reports persisted as JSON; one per day

---

## API surface

| Route                                          | Notes                                       |
|------------------------------------------------|---------------------------------------------|
| `GET /health`                                  | unauthenticated liveness                    |
| `POST /api/auth/login`                         | body `{password}` → `{token}`               |
| `POST /api/auth/verify`                        | 200 if token valid                          |
| `DELETE /api/auth/logout`                      | revoke                                      |
| `GET /api/t212/account?env=demo`               |                                             |
| `GET /api/t212/positions?env=demo`             | also caches into `t212_positions_cache`     |
| `GET /api/t212/instruments?env=demo&search=`   |                                             |
| `GET /api/t212/orders?env=demo`                |                                             |
| `GET /api/t212/order-history?limit=50`         | from local audit table                      |
| `POST /api/t212/orders/market`                 | body `{ticker, quantity}`; +qty = buy       |
| `POST /api/t212/orders/limit`                  | body `{ticker, quantity, limit_price, tif}` |
| `DELETE /api/t212/orders/{order_id}?env=`      |                                             |
| `GET /api/congress/trades?days=30&party=&chamber=&ticker=` |                                 |
| `GET /api/congress/aggregate?days=30`          | tickers ranked by recent activity           |
| `GET /api/congress/legislator/{bioguide_id}`   | includes committees + trades                |
| `POST /api/congress/ingest/trades?pages=3`     | Capitol Trades scrape                       |
| `POST /api/congress/ingest/legislators`        | YAML pull                                   |
| `POST /api/congress/ingest/committees`         | YAML pull                                   |
| `GET /api/funds`                               |                                             |
| `GET /api/funds/{cik}/holdings?quarter=`       |                                             |
| `GET /api/funds/{cik}/diff`                    | added/exited/increased/decreased            |
| `GET /api/funds/ticker/{ticker}/consensus`     | which curated funds hold it                 |
| `POST /api/funds/{cik}/ingest?n_filings=2`     |                                             |
| `POST /api/funds/ingest-all`                   |                                             |
| `GET /api/earnings/upcoming?days_ahead=30`     |                                             |
| `GET /api/earnings/ticker/{ticker}`            |                                             |
| `POST /api/earnings/refresh?env=demo`          | refresh for currently-held tickers          |
| `GET /api/research/days?limit=90`              | calendar list for FE                        |
| `GET /api/research/day/{date}`                 | full report with brief + agent merged       |
| `GET /api/research/picker/preview?top=10`      | see what the picker would surface           |
| `POST /api/research/run?force_ticker=&model=`  | run today's report                          |
| `POST /api/research/regenerate/{date}?model=`  | rerun a day (default Opus)                  |

---

## The research report (the meat)

A pro analyst note shape, high info-density, terminal-grade typography.

### Section taxonomy (16 sections)

1. **Identity strip** *(backend)* — ticker, name, sector, price, change 1d/5d/1m/ytd, 52w hi/lo, mcap, ADV, beta, short interest, next ER, as_of
2. **Stance** *(agent)* — `overweight | neutral | underweight`, horizon `swing | 3mo | 12mo+`, conviction 1-5, 12-month PT, one-line summary
3. **Snapshot** *(agent, ≤60 words)* — what specifically changed today
4. **Why this name** *(backend)* — politician-trade summary (n trades, buys/sells, parties, chambers) + the trade list
5. **Macro context** *(backend, one line)* — 10Y, SPX level + 1M change + RSI, VIX, regime note
6. **Thesis** *(agent, 3-5 sentence lead paragraph)*
7. **Thesis pillars** *(agent, 3-5)* — title + 2-3 sentence body + citations
8. **Scenarios** *(agent)* — bull / base / bear, each with PT, return %, probability %, 2-5 "must be true" conditions; probabilities sum to 100
9. **Catalysts** *(agent)* — date / type (earnings|regulatory|product|macro|event) / title / impact / notes
10. **Risks** *(agent)* — risk / probability / impact / mitigant
11. **Financials snapshot** *(backend)* — last 4-6 quarters revenue, growth, EPS, GM, OM, beat/miss
12. **Valuation** *(backend)* — PE TTM/fwd vs 5y avg vs sector, EV/EBITDA, P/S, FCF yield, div yield
13. **Consensus** *(backend)* — analyst count, mean/high/low PT, buy/hold/sell %, recent rating changes
14. **Peers** *(backend)* — 4-5 peers across mcap, PE fwd, growth, GM, 1m perf
15. **Ownership / positioning** *(backend)* — insider net 3m, institutional %, top 5 13F buyers and sellers last Q, politician net 30d
16. **Options flow** *(backend)* — IV percentile, P/C volume ratio, P/C OI ratio, notable strikes, skew note
17. **Technicals** *(backend)* — 50d/200d MA, RSI, support/resistance, volume pattern
18. **News** *(agent)* — last 14d, ≤12 items, headline + source + date + sentiment + ≤20-word TLDR
19. **Flags** *(agent)* — material regulatory / litigation / governance / ESG issues found in filings or news
20. **Horizon views** *(agent)* — separate swing / 3mo / 12mo+ recommendations with entry/stop/target/zone
21. **Sources** *(agent, numbered)* — every claim in pillars and flags cites by integer `n`

### Division of labor

The agent never invents numbers. The brief is computed deterministically by `research/brief.py` and passed as input. The agent fills only the qualitative blocks. Output is enforced via the `submit_report` tool's `input_schema` — the model is forced to call it exactly once and is incapable of returning malformed JSON.

### Visual layout (FE direction)

Single dense scrolling page, sticky header strip. Three vertical zones: identity → analysis → reference data. Mockup in `/root/trade/PLAN_REPORT_LAYOUT.txt` if needed (currently captured in conversation history).

Density tricks for FE:
- JetBrains Mono `tabular-nums` for every number, right-aligned in tables
- Inline 80×20px uPlot sparklines next to revenue trend and 1y price
- 13px line-height, zebra rows, 1px rule dividers (no boxed cards)
- Color discipline: green/red only for sentiment and ± change; accent only for stance/PT; everything else neutral `--ink-2`
- Inline citation chips `[1]` `[2]` that scroll to source on click, hover-peek the URL
- Sticky header keeps price + stance + PT visible while scrolling

### Cost model

Sonnet 4.6 daily: ~$0.05–$0.15 per report. Opus 4.7 on-demand regenerate: ~$0.40–$0.60. Both benefit from the 5-min prompt-prefix cache for rapid reruns.

---

## Picker (deterministic, runs before agent)

```
score(ticker) = Σ over recent trades T in last 30d:
    side_weight(T)            # +1 buy, -0.5 sell, +0.2 exchange
  × recency_decay(T)          # exp(-days/14)
  × size_bucket(T.amount)     # 1.0 .. 2.5 by range bucket
  × committee_relevance(T)    # 2.0 if legislator's committee matches sector
final = score × bipartisan_bonus    # ×1.25 if trades span ≥2 parties
```

Tie-break: smaller `legislators_count` (favor non-obvious picks).
No-repeat: skip tickers with a ready report in the last 14 days.

---

## Scheduler

- `10:30 UTC daily` (≈ 06:30 ET, before US open) — `congress.ingest_recent(3)` then `research_agent.run_for_today()`
- `:15 hourly during 11:00–21:00 UTC` — `congress.ingest_recent(2)` to catch fresh disclosures
- `Mon 07:00 UTC weekly` — `funds_13f.ingest_all()` (45-day SEC lag means daily refresh is wasted)

---

## Verification pass — what was actually run

| Check                        | Result | Where                                                          |
|------------------------------|--------|----------------------------------------------------------------|
| Capitol Trades scrape        | ✓      | `verify/verify_ptr.py` — 300 rows fetched, 18 in last 30d sample |
| EDGAR 13F XML parse + diff   | ✓      | `verify/verify_13f.py` — ARKK Q1'26 vs Q4'25, top adds/exits resolved |
| OpenFIGI CUSIP resolution    | ✓      | `verify/verify_13f.py` — ~80% hit rate, 10 jobs/batch limit confirmed |
| Research agent schema + loop | code-reviewed | `verify/verify_research.py` — live API call skipped per user (harness strips ANTHROPIC_API_KEY from subprocesses) |
| T212 (read + place + cancel) | skipped per user | trust `reference/7_T212_Debug.py` patterns until live keys available |
| Backend boots                | ✓      | uvicorn lifespan + schema init + all 21 modules import cleanly |
| End-to-end via curl          | ✓      | login → PTR ingest (300 stored) → picker preview returned 5 ranked tickers, top pick `T` got bipartisan bonus |

---

## Decisions log

| Question                            | Answer                                          |
|-------------------------------------|-------------------------------------------------|
| Frontend framework                  | SvelteKit + Tailwind (rejected vanilla and Next.js) |
| Refine before scaffold?             | Yes — drilled into research report structure, picker math, T212 order UX |
| Verify data sources first?          | Yes — ran verify/ scripts for PTR + 13F before any backend code |
| Project root                        | `/root/trade` (reference/ holds originals)      |
| Rating vocabulary                   | `overweight / neutral / underweight` (bank-style allocation) |
| Daily model / on-demand model       | Sonnet 4.6 / Opus 4.7                           |
| Report additions beyond core        | options flow, analyst consensus, ESG/litigation flags, macro context — all four enabled |
| Scaffold order                      | Backend first, frontend next                    |
| Live research run during verify     | Skipped (no API key visible to subprocesses)    |

---

## Open / next steps

1. ~~**SvelteKit frontend**~~ — DONE. Five pages live (Research / Portfolio / Politicians / Funds / Earnings), 14 dense report-section components, type-checks clean with 0 warnings, production build clean. See `/root/trade/frontend/README.md`.
2. **Live research run** once the user provides a working Anthropic key in `backend/.env`
3. **T212 live testing** once demo+live keys are in `backend/.env`
4. **Manual CUSIP overrides** populated for the foreign ADRs OpenFIGI misses
5. **Cache wrappers** around yfinance if rate limits start biting (suggested: 4h TTL for identity/valuation; per-day TTL for financials/consensus). The picker preview already takes ~6s on cold yfinance — this is the most likely first place to bite.
6. **Order-placement UX** — DONE in frontend. Live env requires re-typing password before switching from demo; modal shows existing position + cash-after; 2-step confirm with 3s countdown on live; all orders (including rejected) log to `t212_orders`.
7. **Sparklines** (uPlot) — placeholder. Add when there's a clear win — 1y price next to identity strip, revenue trend next to financials.
8. **Charts** — none yet. Consider adding when the existing tables feel cramped.

---

## Conventions

- Plain `sqlite3` everywhere. No ORM.
- No FastAPI dependency-injection magic beyond `auth.require`.
- One module per integration, modules don't import each other except through clear seams (`research/brief.py` imports `prices`, `funds_13f`, `db`).
- yfinance is *only* imported inside `prices.py` and `earnings.py` and `research/picker.py` and `research/tools.py` — every yfinance call is wrapped in `_safe()` and returns None on failure so the rest of the stack still renders.
- All ingest jobs are idempotent and use `INSERT OR IGNORE` / `INSERT OR REPLACE`.
- Money fields use `_b` (billions), `_m` (millions), `_pct` suffixes consistently.
- Dates are ISO `YYYY-MM-DD` strings in the DB; convert at the edge in routes if needed.

---

## How to resume in a new chat

1. `cat /root/trade/PLAN.md`
2. `ls /root/trade/{backend,frontend}/` to confirm state
3. In one terminal: `cd /root/trade/backend && /root/.venv/bin/uvicorn main:app --reload --port 8765`
4. In another:      `cd /root/trade/frontend && npm run dev` → open `http://127.0.0.1:5173`
5. Log in with `DASH_PASSWORD` from `backend/.env` (default: `devpassword`)
6. Resume from "Open / next steps" above. Real research agent run + T212 live testing are the natural next milestones.

## Verified end-to-end (last)

```
$ curl http://127.0.0.1:5173/health           → {"ok":true}  (FE proxies to BE)
$ POST /api/auth/login {password}             → token issued
$ GET  /api/congress/trades?days=14&limit=3   → real Capitol Trades rows
$ GET  /api/funds                             → 12 curated funds
$ GET  /api/research/days                     → []  (empty; expected — no live agent run yet)
```

Frontend: SPA boots, login gate works, nav routes between 5 pages, sample research report renders all 14 sections.
