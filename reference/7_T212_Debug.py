"""Trading 212 — account explorer and order manager."""
import json
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st
import client
from chat_widget import inject_chat

st.set_page_config(page_title="Trading 212 — Dash", page_icon="📈", layout="wide")
inject_chat()

# ── page header ────────────────────────────────────────────────────────────
col_title, col_badge = st.columns([8, 1])
with col_title:
    st.title("Trading 212")
    st.caption("Equity account explorer and order manager via the T212 Public API v0.")
with col_badge:
    st.markdown(
        '<span style="background:#1c2128;color:#fb923c;font-size:11px;font-weight:600;'
        'padding:3px 10px;border-radius:9999px;border:1px solid #30363d;">v0 API</span>',
        unsafe_allow_html=True,
    )

st.divider()

# Credentials come entirely from backend settings — no sidebar input needed
ENVIRONMENTS = ["Demo (Paper Trading)", "Live (Real Money)"]

with st.sidebar:
    env = st.selectbox("Environment", ENVIRONMENTS, key="t212_env")
    st.caption("[T212 API Docs](https://docs.trading212.com/api)")
    st.caption("[Get API Key](https://helpcentre.trading212.com/hc/en-us/articles/14584770928157)")

e = st.session_state.get("t212_env", ENVIRONMENTS[0])


# ── response renderers (mirror Strava Debug style) ─────────────────────────

def _render_status(result: dict):
    status = result.get("status", 0)
    rl     = result.get("rate_limit", {})
    color  = "#3fb950" if status < 300 else ("#fb923c" if status < 500 else "#f85149")
    caption = ""
    if rl.get("limit"):
        caption = (
            f"Rate limit: {rl.get('used')}/{rl.get('limit')} used"
            f" · {rl.get('remaining')} remaining"
        )
    st.markdown(
        f'<span style="font-family:monospace;font-weight:700;color:{color};">'
        f"HTTP {status}</span>"
        + (f'<span style="color:#484f58;font-size:12px;margin-left:10px;">{caption}</span>'
           if caption else ""),
        unsafe_allow_html=True,
    )


def _render_json(data, height: int = 400):
    pretty = json.dumps(data, indent=2, default=str)
    st.code(pretty, language="json")


def _show(result: dict, dataframe_key: str | None = None):
    """Full response renderer: status + pretty JSON + optional dataframe."""
    _render_status(result)
    data = result.get("data")
    if data is None:
        st.info("Empty response")
        return
    if isinstance(data, list) and dataframe_key:
        if data:
            import pandas as pd
            st.success(f"**{len(data)}** item(s)")
            st.dataframe(pd.DataFrame(data), width="stretch", hide_index=True)
        else:
            st.info("No items returned")
    elif isinstance(data, dict) and "items" in data and dataframe_key:
        import pandas as pd
        items = data.get("items", [])
        if items:
            st.success(f"**{len(items)}** item(s)")
            st.dataframe(pd.DataFrame(items), width="stretch", hide_index=True)
        else:
            st.info("No items returned")
        if data.get("nextPagePath"):
            st.info(f"**Next page cursor:** `{data['nextPagePath']}`")
    with st.expander("Raw JSON"):
        _render_json(data)


# ── tabs ───────────────────────────────────────────────────────────────────
tabs = st.tabs([
    "🏦 Account",
    "📋 Instruments",
    "💼 Positions",
    "📝 Orders",
    "🛒 Place Order",
    "📜 History",
])


# ═══ ACCOUNT ════════════════════════════════════════════════════════════════
with tabs[0]:
    st.subheader("Account Summary")
    st.caption("`GET /api/v0/equity/account/summary` · Rate limit: 1 req / 5 s")

    if st.button("Fetch Account Summary", key="btn_account"):
        with st.spinner("Loading…"):
            try:
                result = client.t212_get("/account/summary", e)
            except Exception as exc:
                st.error(str(exc))
                st.stop()

        _render_status(result)

        if result.get("status") == 200:
            data = result["data"]
            cash        = data.get("cash", {})
            investments = data.get("investments", {})
            cur         = data.get("currency", "")

            m1, m2, m3 = st.columns(3)
            m1.metric("Available to Trade",
                      f"{cash.get('availableToTrade', 0):,.2f} {cur}")
            m2.metric("Total Invested",
                      f"{investments.get('totalCost', 0):,.2f} {cur}")
            m3.metric("Total Value",
                      f"{data.get('totalValue', 0):,.2f} {cur}")

            m4, m5, m6 = st.columns(3)
            m4.metric("Reserved for Orders",
                      f"{cash.get('reservedForOrders', 0):,.2f} {cur}")
            m5.metric("Unrealised P/L",
                      f"{investments.get('unrealizedProfitLoss', 0):,.2f} {cur}")
            m6.metric("Realised P/L",
                      f"{investments.get('realizedProfitLoss', 0):,.2f} {cur}")

        with st.expander("Raw JSON"):
            _render_json(result.get("data", {}))


# ═══ INSTRUMENTS ════════════════════════════════════════════════════════════
with tabs[1]:
    inst_sub = st.radio("Endpoint", ["Instruments", "Exchanges"],
                        horizontal=True, key="inst_radio")

    if inst_sub == "Exchanges":
        st.subheader("Exchanges Metadata")
        st.caption("`GET /api/v0/equity/metadata/exchanges` · Rate limit: 1 req / 30 s")
        if st.button("Fetch Exchanges", key="btn_exchanges"):
            with st.spinner("Loading…"):
                try:
                    result = client.t212_get("/exchanges", e)
                except Exception as exc:
                    st.error(str(exc))
                    st.stop()
            _show(result, dataframe_key="exchanges")

    else:
        st.subheader("All Instruments")
        st.caption("`GET /api/v0/equity/metadata/instruments` · Rate limit: 1 req / 50 s")
        if st.button("Fetch Instruments", key="btn_instruments"):
            with st.spinner("Loading… (may take a moment)"):
                try:
                    result = client.t212_get("/instruments", e)
                except Exception as exc:
                    st.error(str(exc))
                    st.stop()
            st.session_state["t212_instruments"] = result

        if "t212_instruments" in st.session_state:
            result = st.session_state["t212_instruments"]
            _render_status(result)
            data = result.get("data", [])
            if isinstance(data, list) and data:
                import pandas as pd
                search = st.text_input("Filter by ticker or name", key="inst_search")
                filtered = (
                    [i for i in data
                     if search.upper() in (i.get("ticker","") + i.get("name","")).upper()]
                    if search else data
                )
                st.success(f"**{len(filtered)}** instrument(s)" +
                           (f" (filtered from {len(data)})" if search else ""))
                cols = ["ticker", "name", "type", "currencyCode", "isin", "extendedHours"]
                df = pd.DataFrame(filtered[:500])[[c for c in cols if c in pd.DataFrame(filtered[:500]).columns]]
                st.dataframe(df, width="stretch", hide_index=True)
            with st.expander("Raw JSON (first 20)"):
                _render_json(data[:20] if isinstance(data, list) else data)


# ═══ POSITIONS ══════════════════════════════════════════════════════════════
with tabs[2]:
    st.subheader("Open Positions")
    st.caption("`GET /api/v0/equity/positions` · Rate limit: 1 req / 5 s")

    if st.button("Fetch Positions", key="btn_positions"):
        with st.spinner("Loading…"):
            try:
                result = client.t212_get("/positions", e)
            except Exception as exc:
                st.error(str(exc))
                st.stop()
        _show(result, dataframe_key="positions")


# ═══ ORDERS ═════════════════════════════════════════════════════════════════
with tabs[3]:
    order_sub = st.radio(
        "Action",
        ["Pending Orders", "Get Order by ID", "Cancel Order"],
        horizontal=True, key="order_sub",
    )

    if order_sub == "Pending Orders":
        st.subheader("All Pending Orders")
        st.caption("`GET /api/v0/equity/orders` · Rate limit: 1 req / 5 s")
        if st.button("Fetch Pending Orders", key="btn_pending"):
            with st.spinner("Loading…"):
                try:
                    result = client.t212_get("/orders", e)
                except Exception as exc:
                    st.error(str(exc))
                    st.stop()
            _show(result, dataframe_key="orders")

    elif order_sub == "Get Order by ID":
        st.subheader("Get Order by ID")
        st.caption("`GET /api/v0/equity/orders/{id}` · Rate limit: 1 req / 1 s")
        order_id = st.text_input("Order ID", key="get_order_id")
        if st.button("Fetch Order", key="btn_get_order"):
            if not order_id:
                st.warning("Enter an order ID")
            else:
                with st.spinner("Loading…"):
                    try:
                        result = client.t212_get(f"/orders/{order_id}", e)
                    except Exception as exc:
                        st.error(str(exc))
                        st.stop()
                _show(result)

    else:  # Cancel
        st.subheader("Cancel a Pending Order")
        st.caption("`DELETE /api/v0/equity/orders/{id}` · Rate limit: 50 req / 1 min")
        cancel_id = st.text_input("Order ID to cancel", key="cancel_order_id")
        st.warning("⚠️ This will immediately cancel the order on your account.")
        if st.button("Cancel Order", key="btn_cancel", type="primary"):
            if not cancel_id:
                st.warning("Enter an order ID")
            else:
                with st.spinner("Cancelling…"):
                    try:
                        result = client.t212_delete(f"/orders/{cancel_id}", e)
                    except Exception as exc:
                        st.error(str(exc))
                        st.stop()
                _show(result)


# ═══ PLACE ORDER ════════════════════════════════════════════════════════════
with tabs[4]:
    st.subheader("Place Order")
    st.warning("⚠️ Orders placed here are **real** on Live environment.")

    order_type = st.selectbox(
        "Order Type", ["Market", "Limit", "Stop", "Stop Limit"],
        key="place_order_type",
    )

    with st.form("place_order_form"):
        col1, col2 = st.columns(2)
        ticker   = col1.text_input("Ticker", value="AAPL_US_EQ",
                                   help="Instrument ticker, e.g. AAPL_US_EQ")
        quantity = col2.number_input("Quantity", value=0.1, step=0.01, format="%.4f",
                                     help="Positive = BUY · Negative = SELL")

        extended_hours = False
        limit_price    = 0.0
        stop_price     = 0.0
        time_validity  = "DAY"

        if order_type == "Market":
            extended_hours = st.checkbox("Extended Hours", value=False)

        if order_type in ("Limit", "Stop Limit"):
            limit_price = st.number_input("Limit Price", value=0.0, step=0.01, format="%.2f")

        if order_type in ("Stop", "Stop Limit"):
            stop_price = st.number_input("Stop Price", value=0.0, step=0.01, format="%.2f")

        if order_type in ("Limit", "Stop", "Stop Limit"):
            time_validity = st.selectbox("Time Validity", ["DAY", "GOOD_TILL_CANCEL"])

        submitted = st.form_submit_button("Place Order", type="primary")

    if submitted:
        with st.spinner("Placing order…"):
            try:
                if order_type == "Market":
                    result = client.t212_post("/orders/market", e, {
                        "ticker": ticker, "quantity": quantity,
                        "extended_hours": extended_hours,
                    })
                elif order_type == "Limit":
                    result = client.t212_post("/orders/limit", e, {
                        "ticker": ticker, "quantity": quantity,
                        "limit_price": limit_price, "time_validity": time_validity,
                    })
                elif order_type == "Stop":
                    result = client.t212_post("/orders/stop", e, {
                        "ticker": ticker, "quantity": quantity,
                        "stop_price": stop_price, "time_validity": time_validity,
                    })
                else:
                    result = client.t212_post("/orders/stop_limit", e, {
                        "ticker": ticker, "quantity": quantity,
                        "stop_price": stop_price, "limit_price": limit_price,
                        "time_validity": time_validity,
                    })
            except Exception as exc:
                st.error(str(exc))
                st.stop()
        _show(result)


# ═══ HISTORY ════════════════════════════════════════════════════════════════
with tabs[5]:
    hist_sub = st.radio(
        "History Type",
        ["Orders", "Dividends", "Transactions", "Exports", "Request Export"],
        horizontal=True, key="hist_radio",
    )

    if hist_sub in ("Orders", "Dividends", "Transactions"):
        kind = hist_sub.lower()
        st.subheader(f"Historical {hist_sub}")
        st.caption(f"`GET /api/v0/equity/history/{kind}` · Paginated")

        col_lim, col_cur = st.columns(2)
        limit  = col_lim.slider("Items per page", 1, 50, 20, key=f"hist_limit_{kind}")
        cursor = col_cur.text_input("Cursor (blank = first page)", key=f"hist_cursor_{kind}")

        if st.button(f"Fetch {hist_sub}", key=f"btn_hist_{kind}"):
            with st.spinner("Loading…"):
                try:
                    result = client.t212_get(
                        f"/history/{kind}", e,
                        limit=limit,
                        cursor=cursor or None,
                    )
                except Exception as exc:
                    st.error(str(exc))
                    st.stop()
            _show(result, dataframe_key=kind)

    elif hist_sub == "Exports":
        st.subheader("Export List")
        st.caption("`GET /api/v0/equity/history/exports`")
        if st.button("Fetch Exports", key="btn_exports"):
            with st.spinner("Loading…"):
                try:
                    result = client.t212_get("/history/exports", e)
                except Exception as exc:
                    st.error(str(exc))
                    st.stop()
            _show(result, dataframe_key="exports")

    else:  # Request Export
        st.subheader("Request CSV Export")
        st.caption("`POST /api/v0/equity/history/exports`")

        with st.form("export_form"):
            col1, col2 = st.columns(2)
            date_from = col1.date_input("From date", value=date(date.today().year, 1, 1),
                                        key="export_from")
            date_to   = col2.date_input("To date", value=date.today(), key="export_to")
            inc_div   = st.checkbox("Include Dividends",    value=True)
            inc_int   = st.checkbox("Include Interest",     value=True)
            inc_ord   = st.checkbox("Include Orders",       value=True)
            inc_tx    = st.checkbox("Include Transactions", value=True)
            export_submitted = st.form_submit_button("Request Export")

        if export_submitted:
            body = {
                "date_from": datetime.combine(date_from, datetime.min.time()).isoformat(),
                "date_to":   datetime.combine(date_to,   datetime.min.time()).isoformat(),
                "include_dividends":    inc_div,
                "include_interest":     inc_int,
                "include_orders":       inc_ord,
                "include_transactions": inc_tx,
            }
            st.markdown("**Request body:**")
            st.json(body)
            with st.spinner("Requesting export…"):
                try:
                    result = client.t212_post("/history/exports", e, body)
                except Exception as exc:
                    st.error(str(exc))
                    st.stop()
            _show(result)
