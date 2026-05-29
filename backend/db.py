"""SQLite connection + schema. Plain sqlite3 — no ORM."""
import json
import sqlite3
from contextlib import contextmanager
from typing import Iterator

from config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS auth_tokens (
  token       TEXT PRIMARY KEY,
  created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

-- T212 -----------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS t212_orders (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  env           TEXT NOT NULL,           -- 'demo' | 'live'
  ticker        TEXT NOT NULL,
  side          TEXT NOT NULL,           -- 'buy' | 'sell'
  quantity      REAL NOT NULL,
  limit_price   REAL,
  status        TEXT NOT NULL,           -- 'submitted' | 'filled' | 'cancelled' | 'rejected'
  response      TEXT,                    -- raw T212 JSON
  created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS t212_positions_cache (
  env           TEXT PRIMARY KEY,
  payload       TEXT NOT NULL,
  updated_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Earnings (yfinance) --------------------------------------------------------

CREATE TABLE IF NOT EXISTS earnings (
  ticker        TEXT NOT NULL,
  report_date   TEXT NOT NULL,           -- ISO date
  eps_estimate  REAL,
  eps_actual    REAL,
  rev_estimate  REAL,
  rev_actual    REAL,
  time_of_day   TEXT,                    -- 'bmo' | 'amc' | 'tbd'
  surprise_pct  REAL,                    -- EPS surprise %, set once reported
  updated_at    TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (ticker, report_date)
);

-- Congress -------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS legislators (
  bioguide_id     TEXT PRIMARY KEY,
  full_name       TEXT NOT NULL,
  chamber         TEXT,                  -- 'House' | 'Senate'
  party           TEXT,
  state           TEXT,
  district        TEXT,
  leadership_role TEXT,
  photo_url       TEXT,
  updated_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS legislator_committees (
  bioguide_id  TEXT NOT NULL,
  congress     INTEGER NOT NULL,
  committee    TEXT NOT NULL,
  role         TEXT,                     -- 'Chair' | 'Ranking' | 'Member'
  PRIMARY KEY (bioguide_id, congress, committee)
);

-- Source: Capitol Trades (scraper). Politicians may not always map to a
-- bioguide_id immediately, so legislator_trades stores name + chamber + state
-- and we backfill bioguide_id when the legislators table is loaded.
CREATE TABLE IF NOT EXISTS legislator_trades (
  id              TEXT PRIMARY KEY,      -- hash(name, ticker, traded_date, published_date)
  bioguide_id     TEXT,
  full_name       TEXT NOT NULL,
  party           TEXT,
  chamber         TEXT,
  state           TEXT,
  ticker          TEXT,
  exchange        TEXT,
  company         TEXT,
  side            TEXT,                  -- 'buy' | 'sell' | 'exchange'
  traded_date     TEXT,
  published_date  TEXT,
  filed_lag_days  INTEGER,
  amount_range    TEXT,
  price           REAL,
  owner           TEXT,                  -- 'Self' | 'Spouse' | 'Joint' | 'Undisclosed' | 'Child'
  asset_type      TEXT,                  -- 'stock' | 'option' | 'bond' | ...
  source_url      TEXT,
  ingested_at     TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_leg_trades_ticker ON legislator_trades(ticker);
CREATE INDEX IF NOT EXISTS idx_leg_trades_published ON legislator_trades(published_date);
CREATE INDEX IF NOT EXISTS idx_leg_trades_bioguide ON legislator_trades(bioguide_id);

-- 13F ------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS funds (
  cik         TEXT PRIMARY KEY,
  name        TEXT NOT NULL,
  category    TEXT,                      -- 'tech' | 'ai' | 'macro' | ...
  added_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS fund_holdings (
  cik         TEXT NOT NULL,
  quarter     TEXT NOT NULL,             -- 'YYYY-Q#'
  cusip       TEXT NOT NULL,
  ticker      TEXT,
  name        TEXT,
  shares      INTEGER,
  value_usd   INTEGER,
  PRIMARY KEY (cik, quarter, cusip)
);

CREATE TABLE IF NOT EXISTS fund_filings (
  cik         TEXT NOT NULL,
  quarter     TEXT NOT NULL,
  accession   TEXT NOT NULL,
  filed_at    TEXT,
  period_of_report TEXT,
  PRIMARY KEY (cik, quarter)
);

CREATE INDEX IF NOT EXISTS idx_fh_ticker      ON fund_holdings(ticker);
CREATE INDEX IF NOT EXISTS idx_fh_cik_quarter ON fund_holdings(cik, quarter);

-- CUSIP -> ticker cache (filled lazily via OpenFIGI / manual overrides)
CREATE TABLE IF NOT EXISTS cusip_ticker (
  cusip       TEXT PRIMARY KEY,
  ticker      TEXT,
  name        TEXT,
  source      TEXT,                      -- 'openfigi' | 'manual' | 'failed'
  resolved_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Research -------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS research_days (
  date          TEXT NOT NULL,           -- 'YYYY-MM-DD'
  ticker        TEXT NOT NULL,
  status        TEXT NOT NULL,           -- 'pending' | 'ready' | 'failed'
  report_json   TEXT,
  model         TEXT,
  cost_usd      REAL,
  tokens_in     INTEGER,
  tokens_out    INTEGER,
  tool_calls    INTEGER,
  error         TEXT,
  generated_at  TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (date, ticker)             -- multiple names per day
);

CREATE INDEX IF NOT EXISTS idx_research_ticker ON research_days(ticker);

-- yfinance / external-call TTL cache -----------------------------------------
-- Persists across restarts so the picker's per-ticker sector lookups (the
-- hottest path) don't re-hit yfinance on every scoring run.
CREATE TABLE IF NOT EXISTS yf_cache (
  namespace   TEXT NOT NULL,
  key         TEXT NOT NULL,
  payload     TEXT NOT NULL,
  expires_at  REAL,                       -- unix epoch seconds; NULL = never
  PRIMARY KEY (namespace, key)
);
"""


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(str(DB_PATH))
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    c.execute("PRAGMA journal_mode = WAL")
    return c


@contextmanager
def conn() -> Iterator[sqlite3.Connection]:
    c = _conn()
    try:
        yield c
        c.commit()
    finally:
        c.close()


def init_schema() -> None:
    with conn() as c:
        c.executescript(SCHEMA)
    _migrate()


def _migrate() -> None:
    """Idempotent column additions introduced after the initial schema."""
    new_cols = [
        ("earnings",    "surprise_pct",         "REAL"),
        ("legislators", "bills_sponsored",      "INTEGER"),
        ("legislators", "bills_cosponsored",    "INTEGER"),
        ("legislators", "twitter_account",      "TEXT"),
        ("legislators", "official_url",         "TEXT"),
        ("legislators", "birth_year",           "TEXT"),
        ("legislators", "congress_updated_at",  "TEXT"),
    ]
    with conn() as c:
        for table, col, typ in new_cols:
            try:
                c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
            except sqlite3.OperationalError:
                pass  # column already exists
    _migrate_research_days_pk()


def _migrate_research_days_pk() -> None:
    """Rebuild research_days with a composite (date, ticker) PK if it still
    has the original date-only PK. Lets multiple names be covered per day."""
    with conn() as c:
        row = c.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='research_days'"
        ).fetchone()
        if not row or "PRIMARY KEY (date, ticker)" in (row[0] or ""):
            return
        c.executescript("""
            ALTER TABLE research_days RENAME TO research_days_old;
            CREATE TABLE research_days (
              date          TEXT NOT NULL,
              ticker        TEXT NOT NULL,
              status        TEXT NOT NULL,
              report_json   TEXT,
              model         TEXT,
              cost_usd      REAL,
              tokens_in     INTEGER,
              tokens_out    INTEGER,
              tool_calls    INTEGER,
              error         TEXT,
              generated_at  TEXT NOT NULL DEFAULT (datetime('now')),
              PRIMARY KEY (date, ticker)
            );
            INSERT INTO research_days SELECT * FROM research_days_old;
            DROP TABLE research_days_old;
            CREATE INDEX IF NOT EXISTS idx_research_ticker ON research_days(ticker);
        """)


# ── tiny query helpers ──────────────────────────────────────────────────────

def query(sql: str, *params) -> list[dict]:
    with conn() as c:
        rows = c.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


def query_one(sql: str, *params) -> dict | None:
    with conn() as c:
        r = c.execute(sql, params).fetchone()
        return dict(r) if r else None


def execute(sql: str, *params) -> int:
    """Returns lastrowid for inserts, rowcount otherwise."""
    with conn() as c:
        cur = c.execute(sql, params)
        return cur.lastrowid or cur.rowcount


def execute_many(sql: str, rows: list[tuple]) -> int:
    with conn() as c:
        cur = c.executemany(sql, rows)
        return cur.rowcount


def jload(s: str | None) -> dict | list | None:
    return json.loads(s) if s else None


def jdump(obj) -> str:
    return json.dumps(obj, separators=(",", ":"))
