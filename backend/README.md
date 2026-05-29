# trade-dash backend

## Setup

```bash
cd /root/trade/backend
cp .env.example .env       # fill in DASH_PASSWORD, T212 keys, ANTHROPIC_API_KEY
/root/.venv/bin/pip install -r requirements.txt
/root/.venv/bin/uvicorn main:app --reload --port 8765
```

DB auto-creates at first request (default: `trade.db` in this dir).

If `/root/trade/frontend/build/` exists, the backend additionally serves the SvelteKit SPA at `/`. Otherwise it's API-only.

## Running as a systemd service

`/etc/systemd/system/trade.service` is already installed. One process serves both API and the built SPA on port 8765.

```bash
# build the frontend (one-time, redo after FE changes)
cd /root/trade/frontend && npm install && npm run build

# day-to-day
systemctl start trade           # start
systemctl stop trade            # stop
systemctl restart trade         # restart
systemctl status trade          # current state + last log lines
systemctl enable trade          # autostart on boot (already done)

# logs (appended to /root/trade/trade.log)
tail -f /root/trade/trade.log
journalctl -u trade -f          # systemd's own journal stream
```

Once running, open `http://<host>:8765/` — the SPA is served at the root, `/api/*` and `/health` are the backend routes.

## First-run ingest

```bash
# Auth
TOKEN=$(curl -s -X POST localhost:8000/api/auth/login \
  -H 'content-type: application/json' \
  -d '{"password":"YOURPW"}' | jq -r .token)
H="-H authorization: Bearer $TOKEN"

# Load Congress
curl -X POST $H "localhost:8000/api/congress/ingest/legislators"
curl -X POST $H "localhost:8000/api/congress/ingest/committees"
curl -X POST $H "localhost:8000/api/congress/ingest/trades?pages=5"

# Load 13F filings for the curated funds
curl -X POST $H "localhost:8000/api/funds/ingest-all"

# Preview today's pick
curl $H "localhost:8000/api/research/picker/preview" | jq

# Run today's report
curl -X POST $H "localhost:8000/api/research/run" | jq
```

After that the scheduler keeps things fresh:
- 06:30 ET daily — PTR ingest + research agent run
- Hourly during US trading hours — PTR refresh
- Mondays 07:00 UTC — 13F refresh

## Module map

| File              | What lives here                                                  |
|-------------------|------------------------------------------------------------------|
| `main.py`         | FastAPI app, router wiring, lifespan, CORS                       |
| `config.py`       | Env loading + T212 host/key resolution                           |
| `db.py`           | sqlite3 connection, schema (all CREATE TABLE), tiny query helpers|
| `auth.py`         | Password login → token, `require` FastAPI dependency             |
| `cache.py`        | SQLite-backed TTL cache (`yf_cache`) + `@cached` decorator        |
| `t212.py`         | Trading 212 read + write with audit log to `t212_orders`         |
| `prices.py`       | yfinance wrappers (cached): identity, valuation, financials, …   |
| `earnings.py`     | Earnings calendar refresh + queries                              |
| `congress.py`     | Capitol Trades scrape + legislators/committees yaml ingest       |
| `cusip_lookup.py` | CUSIP → ticker cache backed by OpenFIGI                          |
| `funds_13f.py`    | 13F-HR EDGAR ingest + diff per fund + per-ticker consensus       |
| `research/`       | `picker.py` selects ticker, `brief.py` computes data sections,   |
|                   | `tools.py` defines agent tools + the submit_report schema,       |
|                   | `agent.py` runs the Anthropic SDK loop                           |
| `routes/`         | Thin FastAPI routers per module                                  |
| `scheduler.py`    | APScheduler — daily research, hourly PTR, weekly 13F             |

## Caching

`cache.py` provides a SQLite-backed TTL cache (`yf_cache` table) that persists
across restarts. Expensive yfinance calls in `prices.py` are wrapped with
`@cached` (4h–24h TTLs), and the picker's per-ticker sector lookup is cached for
7 days — the hottest path, since it ran once per candidate on every scoring run.
Empty/failed results are never cached, so transient upstream errors stay
retryable.

## Research agent

`research/agent.py` drives the Anthropic Messages API loop:

- **Prompt caching** — `cache_control` breakpoints on the system prompt, the
  tool definitions, and the (large) brief message. Cost accounting credits
  cache reads (0.1×) and debits cache writes (1.25×).
- **Native web search** — uses Anthropic's server-side `web_search` tool
  instead of an HTML scrape; results come back cited.
- **Extended thinking** — enabled on the on-demand Opus regenerate path.
- **Multiple names per day** — `research_days` is keyed `(date, ticker)`, so
  re-running a day surfaces the next-best name rather than overwriting. The
  picker skips tickers with a *ready* report in the last 14 days.
- **Stance drift** — `GET /api/research/day/{date}?ticker=` attaches a
  `stance_drift` block diffing rating/conviction/PT against the prior report.
