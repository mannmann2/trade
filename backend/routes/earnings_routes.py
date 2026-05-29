from fastapi import APIRouter, Depends

import auth
import earnings
import t212

router = APIRouter(prefix="/api/earnings", tags=["earnings"], dependencies=[Depends(auth.require)])


@router.get("/upcoming")
def upcoming(days_ahead: int = 30):
    return earnings.upcoming(days_ahead=days_ahead)


@router.get("/recent")
def recent(days_back: int = 14):
    """Earnings already reported in the current/prior weeks, with beat/miss."""
    return earnings.recent(days_back=days_back)


@router.get("/ticker/{ticker}")
def for_ticker(ticker: str):
    return earnings.for_ticker(ticker) or {}


@router.post("/refresh")
def refresh():
    """Refresh the earnings calendar for currently-held tickers."""
    return t212.refresh_all_earnings()
