"""Verify 13F-HR ingest from EDGAR.

Pulls the two most recent 13F-HR filings for a CIK, parses infotable.xml,
diffs holdings by CUSIP, then resolves the top adds/exits to tickers via
OpenFIGI (free, no key required for low volumes).
"""
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict

import httpx

UA = "trade-dash verify armanmann2@gmail.com"
EDGAR = "https://www.sec.gov"
HDRS = {"User-Agent": UA}
NS = {"f": "http://www.sec.gov/edgar/document/thirteenf/informationtable"}

ARKK_CIK = "0001697748"


def list_13f_filings(cik: str, limit: int = 5) -> list[str]:
    """Return list of filing detail-page URLs, newest first."""
    url = f"{EDGAR}/cgi-bin/browse-edgar?action=getcompany&CIK={cik}&type=13F-HR&dateb=&owner=include&count={limit*2}"
    html = httpx.get(url, headers=HDRS, timeout=20, follow_redirects=True).text
    paths = re.findall(r'(/Archives/edgar/data/\d+/\d+/[^"\']+-index\.htm)', html)
    seen = []
    for p in paths:
        if p not in seen:
            seen.append(p)
        if len(seen) >= limit:
            break
    return [f"{EDGAR}{p}" for p in seen]


def filing_infotable_url(index_url: str) -> tuple[str, str]:
    """Return (infotable.xml url, filing date)."""
    html = httpx.get(index_url, headers=HDRS, timeout=20, follow_redirects=True).text
    # find infotable xml link
    base = index_url.rsplit("/", 1)[0]
    m = re.search(r'href="([^"]*infotable\.xml)"', html, re.I)
    info_url = base + "/" + m.group(1).rsplit("/", 1)[-1] if m else None
    # period of report
    m2 = re.search(r"Period of Report[^<]*</[^>]+>\s*<[^>]+>([\d\-]+)", html)
    period = m2.group(1) if m2 else "?"
    return info_url, period


def parse_holdings(xml_bytes: bytes) -> dict[str, dict]:
    """CUSIP -> aggregated holding (value in $, shares)."""
    root = ET.fromstring(xml_bytes)
    out: dict[str, dict] = defaultdict(lambda: {"name": "", "value": 0, "shares": 0})
    for it in root.findall("f:infoTable", NS):
        cusip = it.findtext("f:cusip", default="", namespaces=NS).strip().upper()
        name = it.findtext("f:nameOfIssuer", default="", namespaces=NS).strip()
        try:
            value = int(it.findtext("f:value", default="0", namespaces=NS))
        except ValueError:
            value = 0
        shares_el = it.find("f:shrsOrPrnAmt/f:sshPrnamt", NS)
        try:
            shares = int(shares_el.text) if shares_el is not None else 0
        except ValueError:
            shares = 0
        out[cusip]["name"] = out[cusip]["name"] or name
        out[cusip]["value"] += value
        out[cusip]["shares"] += shares
    return out


def openfigi_lookup(cusips: list[str]) -> dict[str, str]:
    """CUSIP -> ticker via OpenFIGI. Free tier: 10 jobs/req, 25 req/min."""
    result: dict[str, str] = {}
    for i in range(0, len(cusips), 10):
        batch = cusips[i:i+10]
        body = [{"idType": "ID_CUSIP", "idValue": c, "exchCode": "US"} for c in batch]
        r = httpx.post(
            "https://api.openfigi.com/v3/mapping",
            json=body,
            headers={"Content-Type": "application/json"},
            timeout=20,
        )
        if r.status_code != 200:
            print(f"  OpenFIGI returned {r.status_code}: {r.text[:200]}", file=sys.stderr)
            continue
        for cusip, entry in zip(batch, r.json()):
            data = entry.get("data")
            if data:
                result[cusip] = data[0].get("ticker", "")
    return result


def main():
    print(f"Listing 13F-HR filings for CIK {ARKK_CIK} (ARK Innovation ETF)...")
    filings = list_13f_filings(ARKK_CIK, limit=2)
    print(f"  found {len(filings)} filings (need >=2 for diff)")
    if len(filings) < 2:
        sys.exit("not enough filings to diff")

    info_url_new, period_new = filing_infotable_url(filings[0])
    info_url_old, period_old = filing_infotable_url(filings[1])
    print(f"\nNew filing: {period_new}  ({info_url_new})")
    print(f"Old filing: {period_old}  ({info_url_old})")

    new_xml = httpx.get(info_url_new, headers=HDRS, timeout=30).content
    old_xml = httpx.get(info_url_old, headers=HDRS, timeout=30).content

    new_h = parse_holdings(new_xml)
    old_h = parse_holdings(old_xml)
    print(f"\nHoldings count: new={len(new_h)} old={len(old_h)}")
    print(f"Total value: new=${sum(h['value'] for h in new_h.values())/1e6:,.0f}M "
          f"old=${sum(h['value'] for h in old_h.values())/1e6:,.0f}M")

    added = {c: new_h[c] for c in new_h if c not in old_h}
    exited = {c: old_h[c] for c in old_h if c not in new_h}
    increased: dict[str, dict] = {}
    decreased: dict[str, dict] = {}
    for c in set(new_h) & set(old_h):
        d = new_h[c]["shares"] - old_h[c]["shares"]
        if d > 0:
            increased[c] = {**new_h[c], "delta_shares": d, "delta_value": new_h[c]["value"] - old_h[c]["value"]}
        elif d < 0:
            decreased[c] = {**new_h[c], "delta_shares": d, "delta_value": new_h[c]["value"] - old_h[c]["value"]}

    print(f"\nDiff: added={len(added)}  exited={len(exited)}  increased={len(increased)}  decreased={len(decreased)}")

    # Resolve top 10 names of interest via OpenFIGI
    top_added = sorted(added.items(), key=lambda x: -x[1]["value"])[:10]
    top_exited = sorted(exited.items(), key=lambda x: -x[1]["value"])[:10]
    cusips_to_resolve = [c for c, _ in top_added + top_exited]
    print(f"\nResolving {len(cusips_to_resolve)} CUSIPs via OpenFIGI...")
    tickers = openfigi_lookup(cusips_to_resolve)

    print("\nTop 10 NEW positions:")
    for cusip, h in top_added:
        print(f"  {tickers.get(cusip,'?'):6s} {h['name'][:35]:35s} ${h['value']/1e6:>8,.2f}M  {h['shares']:>10,} sh")

    print("\nTop 10 EXITED positions:")
    for cusip, h in top_exited:
        print(f"  {tickers.get(cusip,'?'):6s} {h['name'][:35]:35s} ${h['value']/1e6:>8,.2f}M  {h['shares']:>10,} sh")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        import traceback
        traceback.print_exc()
        sys.exit(1)
