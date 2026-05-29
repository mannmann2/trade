"""Verify PTR data ingestion via capitoltrades.com.

Scrapes the public trades table (which aggregates House + Senate PTRs) and
parses into our target schema. Reports volume, party split, top tickers,
and disclosure lag stats over the last 30 days.
"""
import re
import sys
from collections import Counter
from datetime import datetime, timedelta

import httpx
from bs4 import BeautifulSoup

UA = "Mozilla/5.0 (trade-dash verify)"
BASE = "https://www.capitoltrades.com/trades"


def parse_politician(text: str) -> dict:
    # "Thomas Kean Jr Republican House NJ"
    parts = text.rsplit(" ", 1)
    state = parts[1] if len(parts) > 1 else ""
    rest = parts[0]
    m = re.search(r"\s(Republican|Democrat|Independent|Libertarian)\s+(House|Senate)\s*$", rest)
    if not m:
        return {"name": rest.strip(), "party": "", "chamber": "", "state": state}
    party, chamber = m.group(1), m.group(2)
    name = rest[: m.start()].strip()
    return {"name": name, "party": party, "chamber": chamber, "state": state}


def parse_issuer(text: str) -> dict:
    # "Analog Devices Inc ADI:US"
    m = re.search(r"\s+([A-Z0-9.\-]{1,8}):([A-Z]{2})\s*$", text)
    if not m:
        return {"company": text.strip(), "ticker": "", "exchange": ""}
    return {
        "company": text[: m.start()].strip(),
        "ticker": m.group(1),
        "exchange": m.group(2),
    }


def parse_date(text: str) -> str:
    for fmt in ("%d %b %Y", "%d %B %Y"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return text


def parse_filed_after(text: str) -> int | None:
    m = re.search(r"(\d+)", text)
    return int(m.group(1)) if m else None


def parse_price(text: str) -> float | None:
    m = re.search(r"[\d,.]+", text.replace("$", ""))
    if not m:
        return None
    try:
        return float(m.group(0).replace(",", ""))
    except ValueError:
        return None


def fetch_page(page: int, page_size: int = 100) -> list[dict]:
    url = f"{BASE}?pageSize={page_size}&page={page}"
    r = httpx.get(url, headers={"User-Agent": UA}, timeout=30, follow_redirects=True)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    table = soup.find("table")
    if not table:
        return []
    rows = []
    for tr in table.find_all("tr")[1:]:
        cells = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
        if len(cells) < 9:
            continue
        pol = parse_politician(cells[0])
        iss = parse_issuer(cells[1])
        rows.append({
            **pol,
            **iss,
            "published": parse_date(cells[2]),
            "traded": parse_date(cells[3]),
            "filed_lag_days": parse_filed_after(cells[4]),
            "owner": cells[5],
            "side": cells[6],
            "size_range": cells[7],
            "price": parse_price(cells[8]),
        })
    return rows


def main():
    print("Fetching last 30 days of congressional trades from capitoltrades.com...")
    all_rows: list[dict] = []
    cutoff = (datetime.now().date() - timedelta(days=30)).isoformat()
    for page in range(1, 11):  # up to 1000 rows
        page_rows = fetch_page(page)
        if not page_rows:
            break
        all_rows.extend(page_rows)
        oldest = min(r["traded"] for r in page_rows if r["traded"])
        print(f"  page {page}: {len(page_rows)} rows, oldest trade: {oldest}")
        if oldest < cutoff:
            break
    print(f"\nTotal fetched: {len(all_rows)}")

    recent = [r for r in all_rows if r["traded"] >= cutoff]
    print(f"Trades in last 30d: {len(recent)}")

    parties = Counter(r["party"] for r in recent)
    chambers = Counter(r["chamber"] for r in recent)
    sides = Counter(r["side"] for r in recent)
    print(f"\nParty:    {dict(parties)}")
    print(f"Chamber:  {dict(chambers)}")
    print(f"Side:     {dict(sides)}")

    tickers = Counter(r["ticker"] for r in recent if r["ticker"])
    print(f"\nDistinct tickers: {len(tickers)}")
    print("Top 15 tickers by trade count:")
    for tk, n in tickers.most_common(15):
        print(f"  {tk:8s} {n}")

    lags = [r["filed_lag_days"] for r in recent if r["filed_lag_days"] is not None]
    if lags:
        lags.sort()
        median = lags[len(lags) // 2]
        print(f"\nDisclosure lag (days): min={min(lags)} median={median} max={max(lags)} n={len(lags)}")

    missing_ticker = sum(1 for r in recent if not r["ticker"])
    print(f"\nRows missing ticker: {missing_ticker} ({100*missing_ticker/max(len(recent),1):.1f}%)")

    print("\nSample row:")
    if recent:
        import json
        print(json.dumps(recent[0], indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"FAIL: {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(1)
