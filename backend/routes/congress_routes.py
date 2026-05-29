from fastapi import APIRouter, Depends, HTTPException

import auth
import congress

router = APIRouter(prefix="/api/congress", tags=["congress"], dependencies=[Depends(auth.require)])


@router.get("/trades")
def get_trades(days: int = 30, limit: int = 200,
               party: str | None = None, chamber: str | None = None, ticker: str | None = None):
    return congress.recent_trades(days=days, limit=limit, party=party, chamber=chamber, ticker=ticker)


@router.get("/aggregate")
def get_aggregate(days: int = 30, limit: int = 50):
    return congress.ticker_aggregate(days=days, limit=limit)


@router.get("/legislator/{bioguide_id}")
def get_legislator(bioguide_id: str):
    leg = congress.legislator(bioguide_id)
    if not leg:
        raise HTTPException(404, "not found")
    leg["trades"] = congress.trades_for_legislator(bioguide_id)
    return leg


@router.post("/ingest/trades")
def ingest_trades(days: int = 180):
    return congress.ingest_recent(days=days)


@router.post("/ingest/legislators")
def ingest_legislators():
    return congress.ingest_legislators()


@router.post("/ingest/committees")
def ingest_committees(congress_num: int = 119):
    return congress.ingest_committees(congress=congress_num)


@router.post("/ingest/stats")
def ingest_stats():
    return congress.ingest_all_member_stats()


