"""13F-HR ingest from EDGAR + holdings diff. Funds are explicitly curated."""
import re
import xml.etree.ElementTree as ET
from collections import defaultdict

import httpx

import db
import cusip_lookup

UA = "trade-dash/0.1 armanmann2@gmail.com"
EDGAR = "https://www.sec.gov"
EDGAR_DATA = "https://data.sec.gov"
HDRS = {"User-Agent": UA}
NS = {"f": "http://www.sec.gov/edgar/document/thirteenf/informationtable"}

# Curated tech/AI-tilted funds. Add/remove via POST/DELETE /api/funds.
DEFAULT_FUNDS = [
    ("0001697748", "ARK Innovation ETF",        "ai-tech"),
    ("0001067983", "Berkshire Hathaway",        "value"),
    ("0001167483", "Tiger Global Management",   "ai-tech"),
    ("0001135730", "Coatue Management",         "ai-tech"),
    ("0001364742", "BlackRock Inc",             "macro"),
    ("0001387322", "Whale Rock Capital",        "ai-tech"),
    ("0001061165", "Lone Pine Capital",         "ai-tech"),
    ("0001088875", "Baillie Gifford",           "growth"),
    ("0001037389", "Renaissance Technologies",  "quant"),
    ("0001423053", "Citadel Advisors",          "macro"),
    ("0001009207", "D.E. Shaw",                 "quant"),
    ("0001603466", "Point72 Asset Management",  "macro"),
]

def ensure_default_funds() -> int:
    db.execute_many(
        "INSERT OR IGNORE INTO funds (cik, name, category) VALUES (?, ?, ?)",
        DEFAULT_FUNDS,
    )
    return len(DEFAULT_FUNDS)


# ── EDGAR JSON API helpers ───────────────────────────────────────────────────

def _get_submissions(cik: str) -> dict:
    """Fetch EDGAR submissions JSON for a CIK using the official data API."""
    padded = cik.zfill(10)
    url = f"{EDGAR_DATA}/submissions/CIK{padded}.json"
    r = httpx.get(url, headers=HDRS, timeout=20, follow_redirects=True)
    r.raise_for_status()
    return r.json()


def _list_13f_filings(cik: str, limit: int = 5) -> list[dict]:
    """Return list of {accession, period} for 13F-HR filings, newest first."""
    data = _get_submissions(cik)
    recent = data.get("filings", {}).get("recent", {})
    forms = recent.get("form", [])
    accessions = recent.get("accessionNumber", [])
    periods = recent.get("reportDate", [])

    filing_dates = recent.get("filingDate", [])

    results: list[dict] = []
    for form, acc, period, filed in zip(forms, accessions, periods, filing_dates):
        if form in ("13F-HR", "13F-HR/A"):
            results.append({"accession": acc, "period": period, "filed": filed})
            if len(results) >= limit:
                break

    # If recent filings list is truncated, check additional pages
    if len(results) < limit:
        extra_files = data.get("filings", {}).get("files", [])
        for ef in extra_files:
            if len(results) >= limit:
                break
            ef_url = f"{EDGAR_DATA}/submissions/{ef['name']}"
            try:
                er = httpx.get(ef_url, headers=HDRS, timeout=20).json()
                for form, acc, period, filed in zip(
                    er.get("form", []),
                    er.get("accessionNumber", []),
                    er.get("reportDate", []),
                    er.get("filingDate", []),
                ):
                    if form in ("13F-HR", "13F-HR/A"):
                        results.append({"accession": acc, "period": period, "filed": filed})
                        if len(results) >= limit:
                            break
            except Exception:
                pass

    return results


def _infotable_url(cik: str, accession: str) -> str | None:
    """Find the INFORMATION TABLE XML URL from the filing HTML index."""
    cik_int = int(cik)  # strip leading zeros for the path
    acc_nodash = accession.replace("-", "")
    index_url = f"{EDGAR}/Archives/edgar/data/{cik_int}/{acc_nodash}/{accession}-index.htm"
    r = httpx.get(index_url, headers=HDRS, timeout=20, follow_redirects=True)
    if r.status_code != 200:
        return None
    # Each file row has: sequence, description, filename, type, size
    # We want the XML file whose type is "INFORMATION TABLE"
    for row in re.findall(r'<tr[^>]*>(.*?)</tr>', r.text, re.S | re.I):
        cells = re.findall(r'<td[^>]*>(.*?)</td>', row, re.S | re.I)
        text = [re.sub(r'<[^>]+>', '', c).strip() for c in cells]
        hrefs = re.findall(r'href="([^"]+\.xml)"', row, re.I)
        if hrefs and "INFORMATION TABLE" in text:
            fname = hrefs[0].rsplit("/", 1)[-1]
            return f"{EDGAR}/Archives/edgar/data/{cik_int}/{acc_nodash}/{fname}"
    return None


def _table_value_total(cik: str, accession: str) -> int | None:
    """Return the tableValueTotal (always in USD thousands) from primary_doc.xml.
    Used to detect whether infotable values are already in USD or in thousands."""
    cik_int = int(cik)
    acc_nodash = accession.replace("-", "")
    url = f"{EDGAR}/Archives/edgar/data/{cik_int}/{acc_nodash}/primary_doc.xml"
    try:
        r = httpx.get(url, headers=HDRS, timeout=15)
        if r.status_code != 200:
            return None
        root = ET.fromstring(r.content)
        for ns in ("http://www.sec.gov/edgar/thirteenffiler", ""):
            prefix = f"{{{ns}}}" if ns else ""
            el = root.find(f".//{prefix}tableValueTotal")
            if el is not None and el.text:
                return int(el.text.replace(",", ""))
    except Exception:
        pass
    return None


def _parse_infotable(xml_bytes: bytes) -> dict[str, dict]:
    root = ET.fromstring(xml_bytes)
    out: dict[str, dict] = defaultdict(lambda: {"name": "", "value": 0, "shares": 0})
    for it in root.findall("f:infoTable", NS):
        cusip = (it.findtext("f:cusip", default="", namespaces=NS) or "").strip().upper()
        if not cusip:
            continue
        put_call = (it.findtext("f:putCall", default="", namespaces=NS) or "").strip()
        # Options share a CUSIP with the underlying; suffix the key so they stay separate rows
        key = f"{cusip}:{put_call}" if put_call else cusip
        name = (it.findtext("f:nameOfIssuer", default="", namespaces=NS) or "").strip()
        try:
            value = int(it.findtext("f:value", default="0", namespaces=NS))
        except (TypeError, ValueError):
            value = 0
        shares_el = it.find("f:shrsOrPrnAmt/f:sshPrnamt", NS)
        try:
            shares = int(shares_el.text) if shares_el is not None and shares_el.text else 0
        except ValueError:
            shares = 0
        out[key]["name"] = out[key]["name"] or name
        out[key]["value"] += value
        out[key]["shares"] += shares
    return out


def _period_to_quarter(period: str) -> str:
    # period is 'YYYY-MM-DD' end-of-quarter
    y, m, _ = period.split("-")
    q = (int(m) - 1) // 3 + 1
    return f"{y}-Q{q}"


# ── ingest ──────────────────────────────────────────────────────────────────

def ingest_fund(cik: str, n_filings: int = 2) -> dict:
    """Fetch the latest N 13F-HR filings for a fund and load holdings."""
    cik = cik.zfill(10)
    filings = _list_13f_filings(cik, limit=n_filings)
    summary = {"cik": cik, "loaded_quarters": [], "skipped": []}

    for filing in filings:
        accession = filing["accession"]
        period = filing["period"]
        if not period:
            summary["skipped"].append(accession)
            continue
        quarter = _period_to_quarter(period)
        if db.query_one("SELECT 1 FROM fund_filings WHERE cik = ? AND quarter = ?", cik, quarter):
            continue
        info_url = _infotable_url(cik, accession)
        if not info_url:
            summary["skipped"].append(accession)
            continue
        xml = httpx.get(info_url, headers=HDRS, timeout=30).content
        holdings = _parse_infotable(xml)

        # SEC 13F tableValueTotal is always in USD thousands.
        # Most filers also report infotable values in thousands; a few (e.g. BlackRock)
        # report in actual USD.  Detect by comparing the two: if sum(values) ≈ total,
        # they're in thousands → multiply by 1000.  If sum ≈ total × 1000, already USD.
        tvt = _table_value_total(cik, accession)
        if tvt and tvt > 0:
            sum_val = sum(h["value"] for h in holdings.values())
            if sum_val > 0 and (sum_val / tvt) < 10:  # ratio < 10 → values are in thousands
                for h in holdings.values():
                    h["value"] *= 1000

        # For options the key is "CUSIP:Put"/"CUSIP:Call"; resolve ticker from base CUSIP only.
        # Pass names so resolve_many can fall back to name-based search for foreign-domicile
        # companies (e.g. Spotify, CRISPR) whose CUSIPs OpenFIGI doesn't index directly.
        base_cusips = list({c.split(":")[0] for c in holdings})
        cusip_names = {c.split(":")[0]: h["name"] for c, h in holdings.items() if h["name"]}
        ticker_map = cusip_lookup.resolve_many(base_cusips, names=cusip_names)
        rows = [
            (cik, quarter, c, ticker_map.get(c.split(":")[0]), h["name"], h["shares"], h["value"])
            for c, h in holdings.items()
        ]
        db.execute_many(
            "INSERT OR REPLACE INTO fund_holdings "
            "(cik, quarter, cusip, ticker, name, shares, value_usd) VALUES (?,?,?,?,?,?,?)",
            rows,
        )
        db.execute(
            "INSERT OR REPLACE INTO fund_filings (cik, quarter, accession, filed_at, period_of_report) VALUES (?,?,?,?,?)",
            cik, quarter, accession, filing.get("filed"), period,
        )
        summary["loaded_quarters"].append(quarter)
    if summary["loaded_quarters"]:
        _invalidate_top_tickers_cache()
    return summary


def ingest_all() -> list[dict]:
    return [ingest_fund(row["cik"]) for row in db.query("SELECT cik FROM funds")]


# ── fund management ──────────────────────────────────────────────────────────

def lookup_fund_name(cik: str) -> str | None:
    """Fetch the fund's name from EDGAR submissions metadata."""
    try:
        data = _get_submissions(cik.zfill(10))
        return data.get("name") or None
    except Exception:
        return None


def add_fund(cik: str, name: str | None = None, category: str | None = None) -> dict:
    """Add a fund by CIK. Auto-fetches name from EDGAR if not provided."""
    cik = cik.zfill(10)
    if not name:
        name = lookup_fund_name(cik) or cik
    db.execute(
        "INSERT OR IGNORE INTO funds (cik, name, category) VALUES (?, ?, ?)",
        cik, name, category,
    )
    return {"cik": cik, "name": name, "category": category}


def delete_fund(cik: str) -> int:
    """Remove a fund and all its holdings/filings from the DB."""
    cik = cik.zfill(10)
    db.execute("DELETE FROM fund_holdings WHERE cik = ?", cik)
    db.execute("DELETE FROM fund_filings WHERE cik = ?", cik)
    return db.execute("DELETE FROM funds WHERE cik = ?", cik)


# ── reads ───────────────────────────────────────────────────────────────────

def list_funds() -> list[dict]:
    return db.query("""
        SELECT f.*,
               CAST(julianday('now') - julianday(ff.filed_at) AS INTEGER) AS filed_lag_days,
               COALESCE(hc.cnt, 0) AS holdings_count
        FROM funds f
        LEFT JOIN fund_filings ff
          ON ff.cik = f.cik
          AND ff.quarter = (SELECT MAX(quarter) FROM fund_filings WHERE cik = f.cik)
        LEFT JOIN (SELECT cik, COUNT(*) AS cnt FROM fund_holdings GROUP BY cik) hc
          ON hc.cik = f.cik
        ORDER BY f.name
    """)


def fund_quarters(cik: str) -> list[str]:
    """Return all ingested quarters for a fund, newest first."""
    cik = cik.zfill(10)
    rows = db.query(
        "SELECT DISTINCT quarter FROM fund_holdings WHERE cik = ? ORDER BY quarter DESC", cik
    )
    return [r["quarter"] for r in rows]


def fund_holdings(cik: str, quarter: str | None = None) -> list[dict]:
    cik = cik.zfill(10)
    if quarter is None:
        latest = db.query_one(
            "SELECT MAX(quarter) AS q FROM fund_holdings WHERE cik = ?", cik
        )
        quarter = latest["q"] if latest else None
    if not quarter:
        return []
    return db.query(
        "SELECT * FROM fund_holdings WHERE cik = ? AND quarter = ? ORDER BY value_usd DESC",
        cik, quarter,
    )


def fund_diff(cik: str) -> dict:
    """Latest quarter vs prior quarter for a fund."""
    cik = cik.zfill(10)
    quarters = db.query(
        "SELECT DISTINCT quarter FROM fund_holdings WHERE cik = ? ORDER BY quarter DESC LIMIT 2",
        cik,
    )
    if len(quarters) < 2:
        return {"cik": cik, "error": "need two quarters of data"}
    new_q, old_q = quarters[0]["quarter"], quarters[1]["quarter"]
    new_h = {r["cusip"]: r for r in fund_holdings(cik, new_q)}
    old_h = {r["cusip"]: r for r in fund_holdings(cik, old_q)}

    def row(cusip, h_new, h_old):
        return {
            "cusip": cusip,
            "ticker": (h_new or h_old)["ticker"],
            "name": (h_new or h_old)["name"],
            "old_shares": h_old["shares"] if h_old else 0,
            "new_shares": h_new["shares"] if h_new else 0,
            "old_value":  h_old["value_usd"] if h_old else 0,
            "new_value":  h_new["value_usd"] if h_new else 0,
            "delta_shares": (h_new["shares"] if h_new else 0) - (h_old["shares"] if h_old else 0),
            "delta_value":  (h_new["value_usd"] if h_new else 0) - (h_old["value_usd"] if h_old else 0),
        }

    added = [row(c, new_h[c], None) for c in new_h if c not in old_h]
    exited = [row(c, None, old_h[c]) for c in old_h if c not in new_h]
    common = [row(c, new_h[c], old_h[c]) for c in new_h if c in old_h]
    increased = [r for r in common if r["delta_shares"] > 0]
    decreased = [r for r in common if r["delta_shares"] < 0]

    added.sort(key=lambda r: -r["new_value"])
    exited.sort(key=lambda r: -r["old_value"])
    increased.sort(key=lambda r: -r["delta_value"])
    decreased.sort(key=lambda r: r["delta_value"])

    # Fetch accession numbers so the frontend can link to EDGAR filings
    filings = {
        r["quarter"]: r["accession"]
        for r in db.query(
            "SELECT quarter, accession FROM fund_filings WHERE cik = ? AND quarter IN (?, ?)",
            cik, new_q, old_q,
        )
    }

    def edgar_url(quarter: str) -> str | None:
        acc = filings.get(quarter)
        if not acc:
            return None
        cik_int = int(cik)
        acc_nodash = acc.replace("-", "")
        return f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nodash}/{acc}-index.htm"

    return {
        "cik": cik, "old_quarter": old_q, "new_quarter": new_q,
        "old_quarter_url": edgar_url(old_q),
        "new_quarter_url": edgar_url(new_q),
        "added": added, "exited": exited,
        "increased": increased, "decreased": decreased,
        "new_total_value": sum(r["value_usd"] for r in new_h.values()),
        "old_total_value": sum(r["value_usd"] for r in old_h.values()),
    }


_top_tickers_cache: list[dict] | None = None


def _invalidate_top_tickers_cache() -> None:
    global _top_tickers_cache
    _top_tickers_cache = None


def top_tickers(n: int = 30) -> list[dict]:
    """Top tickers by fund count across all curated funds, using each fund's latest quarter.
    Result is cached in process and invalidated whenever holdings are updated via ingest."""
    global _top_tickers_cache
    if _top_tickers_cache is not None:
        return _top_tickers_cache[:n]
    rows = db.query("""
        WITH latest AS (
            SELECT cik, MAX(quarter) AS quarter FROM fund_holdings GROUP BY cik
        )
        SELECT h.ticker,
               COUNT(DISTINCT h.cik) AS fund_count,
               SUM(h.value_usd)      AS total_value,
               SUM(h.shares)         AS total_shares,
               MAX(h.quarter)        AS quarter
        FROM fund_holdings h
        JOIN funds f  ON f.cik = h.cik
        JOIN latest l ON l.cik = h.cik AND l.quarter = h.quarter
        WHERE h.ticker IS NOT NULL
          AND h.cusip NOT LIKE '%:%'
        GROUP BY h.ticker
        ORDER BY fund_count DESC, total_value DESC
        LIMIT 100
    """)
    _top_tickers_cache = [dict(r) for r in rows]
    return _top_tickers_cache[:n]


def ticker_consensus(ticker: str, quarter: str | None = None) -> dict:
    """Cross-fund view: which curated funds hold this ticker, with QoQ delta per fund."""
    if quarter is None:
        latest = db.query_one("SELECT MAX(quarter) AS q FROM fund_holdings WHERE ticker = ?", ticker)
        quarter = latest["q"] if latest else None
    if not quarter:
        return {"ticker": ticker, "holders": []}

    rows = db.query("""
        SELECT f.name AS fund_name, h.cik, h.cusip, h.shares, h.value_usd
        FROM fund_holdings h JOIN funds f ON f.cik = h.cik
        WHERE h.ticker = ? AND h.quarter = ?
        ORDER BY h.value_usd DESC
    """, ticker, quarter)

    if not rows:
        return {"ticker": ticker, "quarter": quarter, "holders": []}

    # Fetch all previous-quarter data in one CTE query instead of 2 queries per row.
    # prev_q finds each fund's most recent quarter before `quarter`.
    # LEFT JOIN gives us the prior holding (NULL cols if they didn't hold this ticker then).
    unique_ciks = list({row["cik"] for row in rows})
    ph = ",".join("?" * len(unique_ciks))
    prev_rows = db.query(f"""
        WITH prev_q AS (
            SELECT cik, MAX(quarter) AS quarter
            FROM fund_holdings
            WHERE cik IN ({ph}) AND quarter < ?
            GROUP BY cik
        )
        SELECT pq.cik, h.cusip, h.shares, h.value_usd
        FROM prev_q pq
        LEFT JOIN fund_holdings h
            ON h.cik = pq.cik AND h.quarter = pq.quarter AND h.ticker = ?
    """, *unique_ciks, quarter, ticker)

    # Ciks that have ANY prior quarter data (even if they didn't hold this ticker)
    has_prev = {r["cik"] for r in prev_rows}
    # Map (cik, cusip) → prior holding row
    prev_map = {(r["cik"], r["cusip"]): r for r in prev_rows if r["cusip"] is not None}

    holders = []
    for row in rows:
        cik, cusip = row["cik"], row["cusip"]
        put_call = cusip.split(":")[1] if ":" in cusip else None
        old = prev_map.get((cik, cusip))

        if old:
            delta_shares = row["shares"] - old["shares"]
            delta_value  = row["value_usd"] - old["value_usd"]
            status = "increased" if delta_shares > 0 else "decreased" if delta_shares < 0 else "unchanged"
        elif cik in has_prev:
            delta_shares, delta_value, status = row["shares"], row["value_usd"], "new"
        else:
            delta_shares, delta_value, status = None, None, "existing"

        holders.append({
            "fund_name":    row["fund_name"],
            "cik":          cik,
            "cusip":        cusip,
            "shares":       row["shares"],
            "value_usd":    row["value_usd"],
            "put_call":     put_call,
            "status":       status,
            "delta_shares": delta_shares,
            "delta_value":  delta_value,
        })

    return {"ticker": ticker, "quarter": quarter, "holders": holders}
