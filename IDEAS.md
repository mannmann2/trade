# trade-dash — Improvement backlog

Captured from a codebase review on 2026-05-28. Two groups were already
implemented (see "Done" at the bottom); everything below is pending.

---

## 1. Signal intelligence (the real differentiator)

The app sits on data nobody else bundles together. The biggest untapped value
is *measuring* the signals, not just displaying them.

- **Signal backtesting / scorecard** ⭐ flagship
  For each disclosed politician trade and 13F holding, pull forward returns
  (30/90/180d) via yfinance and aggregate hit-rate per politician, per
  committee, per party, per fund. Turns the picker score from a heuristic into
  something validated, and powers a "top performers" leaderboard.
- **Picker → outcome attribution**
  Once `research_days` fills up, track each pick's price vs. the report's
  bull/base/bear PTs and conviction. A "how is the agent doing?" panel.
- **Cross-signal confluence view**
  Rank names where politicians *and* curated 13F funds are both accumulating
  *and* a catalyst is upcoming. Today those three signals live on separate
  pages; a single confluence ranking would be unique.

## 2. Finish the half-wired features

- **Ownership: insider + institutional**
  `+page.svelte` renders `insider_net_3m_m` and `institutional_pct`, but
  `brief.py::_ownership` never computes them and `prices.py` has no
  insider/institutional functions — the panels silently hide. yfinance exposes
  both (`insider_transactions`, `institutional_holders`). Wire them up.
- **Sources `accessed` date**
  FE types expect `s.accessed` (`types.ts`) but the `submit_report` schema never
  produces it. Either drop the field or have the agent populate it.
- **Earnings is empty**
  The `earnings` refresh only runs manually for held tickers. Auto-refresh for
  picker/watchlist tickers via the scheduler so the calendar is populated.

## 3. Alerts & proactive surfacing

- **Push/email alerts** on: a new high-score picker pick, an unusually large
  politician buy (5M+ bucket), or an earnings date within 48h for a held name.
  (Harness has a push tool; user email is on file.)
- **Daily digest email** summarizing the day's research note + notable
  disclosures.

## 4. Portfolio & UX

- **Portfolio-level research synthesis** — an agent pass over actual T212
  holdings (concentration, sector tilt, earnings exposure next 2 weeks) rather
  than only single-name notes.
- **Spend dashboard** — `cost_usd`/tokens are logged per report but never shown;
  a small running-cost panel closes the loop. (Now more meaningful since cost
  accounting includes prompt-cache read/write tokens.)
- **Watchlist** — a first-class table for names that aren't T212 positions or
  politician-surfaced.

---

## Done (2026-05-28)

- **yfinance cache** — SQLite-backed TTL cache (`cache.py`, `yf_cache` table).
  Picker sector lookups cached 7d → ~10× faster scoring (174s → 18s cold→warm).
- **Research agent upgrades** — prompt caching (+ cache-aware cost), native
  server-side web search (replaced DuckDuckGo scrape), extended thinking on the
  Opus regenerate path, multi-name days (composite `(date, ticker)` PK), and a
  stance-drift badge vs. the prior report.
