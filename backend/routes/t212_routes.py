from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

import auth
import t212

router = APIRouter(prefix="/api/t212", tags=["t212"], dependencies=[Depends(auth.require)])


@router.get("/diag")
def diag():
    """Diagnostic: probes every scope against the configured host and
    returns each result plus a fingerprint of the API key."""
    return t212.diag()


@router.get("/account")
def get_account():
    return t212.account()


@router.get("/positions")
def get_positions():
    # sync_positions() also detects holding changes and refreshes the
    # earnings calendar for affected tickers (in the background).
    return t212.sync_positions()


@router.get("/instruments")
def get_instruments(search: str | None = None):
    return t212.instruments(search=search)


@router.get("/orders")
def get_orders():
    return t212.orders()


@router.get("/order-history")
def get_order_history(limit: int = 50):
    return t212.order_history(limit=limit)


class MarketOrder(BaseModel):
    ticker: str
    quantity: float = Field(..., description="Positive = buy, negative = sell.")


class LimitOrder(MarketOrder):
    limit_price: float
    time_in_force: str = "DAY"


@router.post("/orders/market")
def post_market(body: MarketOrder):
    return t212.place_market(body.ticker, body.quantity)


@router.post("/orders/limit")
def post_limit(body: LimitOrder):
    return t212.place_limit(body.ticker, body.quantity, body.limit_price, body.time_in_force)


@router.delete("/orders/{order_id}")
def delete_order(order_id: str):
    return t212.cancel(order_id)
