from fastapi import APIRouter, Depends, HTTPException

import auth
from research import agent as research_agent
from research import picker as research_picker

router = APIRouter(prefix="/api/research", tags=["research"], dependencies=[Depends(auth.require)])


@router.get("/days")
def list_days(limit: int = 90):
    return research_agent.list_days(limit=limit)


@router.get("/day/{date}")
def get_day(date: str, ticker: str | None = None):
    row = research_agent.get_day(date, ticker=ticker)
    if not row:
        raise HTTPException(404, "no report for that date")
    return row


@router.get("/picker/preview")
def picker_preview(window_days: int = 30, top: int = 10):
    """See what the picker would surface, without running an agent."""
    scored = research_picker.score_tickers(window_days=window_days)
    return scored[:top]


@router.post("/run")
def run_today(force_ticker: str | None = None, model: str | None = None):
    return research_agent.run_for_today(model=model, force_ticker=force_ticker)


@router.post("/regenerate/{date}")
def regen(date: str, ticker: str, model: str | None = None):
    return research_agent.regenerate(date, ticker, model=model)
