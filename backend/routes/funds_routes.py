import threading

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

import auth
import funds_13f
import cusip_lookup

router = APIRouter(prefix="/api/funds", tags=["funds"], dependencies=[Depends(auth.require)])


class AddFundRequest(BaseModel):
    cik: str
    name: str | None = None
    category: str | None = None


@router.get("")
def list_funds():
    return funds_13f.list_funds()


@router.post("")
def add_fund(body: AddFundRequest):
    return funds_13f.add_fund(body.cik, name=body.name, category=body.category)


@router.delete("/{cik}")
def delete_fund(cik: str):
    deleted = funds_13f.delete_fund(cik)
    if not deleted:
        raise HTTPException(404, "fund not found")
    return {"ok": True}


@router.get("/lookup/{cik}")
def lookup_fund(cik: str):
    name = funds_13f.lookup_fund_name(cik)
    if not name:
        raise HTTPException(404, "CIK not found on EDGAR")
    return {"cik": cik.zfill(10), "name": name}


@router.get("/{cik}/quarters")
def get_quarters(cik: str):
    return funds_13f.fund_quarters(cik)


@router.get("/{cik}/holdings")
def get_holdings(cik: str, quarter: str | None = None):
    return funds_13f.fund_holdings(cik, quarter=quarter)


@router.get("/{cik}/diff")
def get_diff(cik: str):
    return funds_13f.fund_diff(cik)


@router.get("/top-tickers")
def get_top_tickers(n: int = 30):
    return funds_13f.top_tickers(n)


@router.get("/ticker/{ticker}/consensus")
def ticker_consensus(ticker: str, quarter: str | None = None):
    return funds_13f.ticker_consensus(ticker, quarter=quarter)


@router.post("/{cik}/ingest")
def ingest_one(cik: str, n_filings: int = 2):
    return funds_13f.ingest_fund(cik, n_filings=n_filings)


_ingest_status: dict = {"running": False, "last": None}

def _run_ingest_all() -> None:
    try:
        result = funds_13f.ingest_all()
        _ingest_status["last"] = result
    except Exception as exc:
        _ingest_status["last"] = {"error": str(exc)}
    finally:
        _ingest_status["running"] = False


@router.post("/ingest-all")
def ingest_all():
    """Kick off background ingest of all funds. Returns immediately; poll GET /ingest-all/status."""
    if _ingest_status["running"]:
        return {"started": False, "reason": "already running"}
    _ingest_status["running"] = True
    _ingest_status["last"] = None
    threading.Thread(target=_run_ingest_all, daemon=True).start()
    return {"started": True}


@router.get("/ingest-all/status")
def ingest_all_status():
    return _ingest_status


_resolve_status: dict = {"running": False, "last": None}

def _run_resolve(limit: int) -> None:
    try:
        result = cusip_lookup.resolve_failed(limit=limit)
        funds_13f._invalidate_top_tickers_cache()
        _resolve_status["last"] = result
    except Exception as exc:
        _resolve_status["last"] = {"error": str(exc)}
    finally:
        _resolve_status["running"] = False


@router.post("/resolve-cusips")
def resolve_cusips(limit: int = 5000):
    """Kick off background OpenFIGI re-resolution of all previously-failed CUSIPs.
    Returns immediately; poll GET /resolve-cusips/status to check progress."""
    if _resolve_status["running"]:
        return {"started": False, "reason": "already running"}
    _resolve_status["running"] = True
    _resolve_status["last"] = None
    t = threading.Thread(target=_run_resolve, args=(limit,), daemon=True)
    t.start()
    return {"started": True}


@router.get("/resolve-cusips/status")
def resolve_cusips_status():
    return _resolve_status
