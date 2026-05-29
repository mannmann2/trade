# trade-dash frontend

SvelteKit (TS) + Tailwind v3, SPA mode (adapter-static). Talks to the FastAPI backend at `:8765` via a Vite proxy.

## Setup

```bash
cd /root/trade/frontend
npm install
npm run dev          # → http://127.0.0.1:5173  (proxies /api and /health to :8765)
```

The backend must be running on `http://127.0.0.1:8765`:

```bash
cd /root/trade/backend
/root/.venv/bin/uvicorn main:app --host 127.0.0.1 --port 8765 --reload
```

First-run: log in with `DASH_PASSWORD` from `backend/.env`. Then trigger ingest from the relevant pages (Politicians: ↻ refresh; Funds: ↻ all curated funds), or use the curl recipe in `backend/README.md`.

## Production build

```bash
npm run build        # → ./build (static SPA, served with any static host)
npm run preview      # → http://127.0.0.1:4173
```

## Project map

```
src/
  app.html, app.css, app.d.ts
  routes/
    +layout.{ts,svelte}          auth gate, sticky top nav, login form
    +page.svelte                 RESEARCH page (default landing)
    portfolio/+page.svelte       T212 holdings + order modal + demo/live toggle
    politicians/+page.svelte     PTR table + filter bar + legislator drawer
    funds/+page.svelte           per-fund 13F diff + cross-fund consensus
    earnings/+page.svelte        upcoming earnings, grouped by week
  lib/
    api.ts                       fetch wrapper + typed module clients
    types.ts                     full domain types (reports, trades, funds, T212)
    fmt.ts                       Intl-backed number/date/delta formatters
    portfolio/
      OrderModal.svelte          2-step confirm with 3s countdown on live env
    research/
      sample.ts                  hand-crafted NVDA report fixture
      Report.svelte              full report renderer (composes sections below)
      IdentityStrip.svelte       sticky header: ticker, stance, price, PT
      MacroLine.svelte           one-line macro context strip
      WhyPicked.svelte           seed signal + expandable politician-trade list
      Thesis.svelte              lead paragraph + 3-5 numbered pillars
      Scenarios.svelte           bull / base / bear table with PT, prob, must-be-true
      CatalystsRisks.svelte      two-column: catalysts | risks
      FinancialsValuation.svelte three-column: financials | valuation | street consensus
      Peers.svelte               peer comp table with focus highlight
      Ownership.svelte           top 13F buyers/sellers + politician net 30d
      OptionsTechnicals.svelte   IV, P/C ratios, notable strikes | MA, RSI, support/resistance
      News.svelte                last 14d, sentiment-coded
      Flags.svelte               material regulatory / litigation / governance issues
      HorizonViews.svelte        swing / 3mo / 12mo+ with entry/stop/target
      Sources.svelte             numbered citation list (anchors for [n] chips)
      CalendarDrawer.svelte      archive of past daily reports
```

## Design tokens

All colors and spacing flow from `src/app.css`:

- `--paper / --paper-2 / --paper-3` — surfaces (near-black research terminal feel)
- `--ink / --ink-2 / --ink-mute` — text
- `--accent` — steel blue `#4f8cff`, used only for stance, PTs, focus states, cite chips
- `--positive / --negative / --warning` — semantic, used only for deltas/sentiment/severity

Fonts loaded from Google: Inter (body), JetBrains Mono (all numerics, tabular-nums), Instrument Serif (page titles).

## Sample report

If no real reports have been generated, the landing page shows an empty state with the picker preview and a `View sample report` button. The sample uses `lib/research/sample.ts` — a hand-crafted NVDA report that exercises every section. This is what to look at to evaluate the layout without spending Claude tokens.

## Notable conventions

- `lib/api.ts` injects the bearer token from localStorage. A 401 from any call clears the token and bounces the user to the login screen.
- SvelteKit is configured for SPA (`adapter-static` with `fallback: 'index.html'`, `ssr=false`, `prerender=false`) because every page is auth-gated and talks to a local backend.
- Every number is formatted through `lib/fmt.ts` so we don't accidentally render unformatted floats.
- Tables use `.dense-table` for the Bernstein-style compactness.
