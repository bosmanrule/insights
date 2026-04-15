"""Streamlit front-end for the Insights assistant.

Run locally:

    streamlit run app/main.py

The app gates access behind a ``user_id`` login (looked up against
``dev_customers``), shows per-tier quota in the sidebar, streams answers from
the LangChain SQL agent, and renders an optional Plotly chart when a tabular
result is available.
"""

from __future__ import annotations

import io

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from src.agent.chart_tool import maybe_build_chart
from src.agent.sql_agent import AgentResponse, build_agent
from src.auth.rbac import AuthError, Customer, QuotaExceededError, authenticate, increment_usage
from src.bq.client import get_bq_client
from src.config import get_settings
from src.utils.logging import get_logger

load_dotenv()
logger = get_logger(__name__)


# ── Streamlit page setup ───────────────────────────────────────────────────
st.set_page_config(
    page_title="Demografy Insights",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Inject Demografy brand CSS. Kept inline so the repo stays single-file runnable.
st.markdown(
    """
    <style>
      html, body, [class^="css"]  { font-family: 'Inter', 'Helvetica Neue', sans-serif; }
      .stChatMessage { border-radius: 12px; }
      .demografy-header {
        display: flex; align-items: center; gap: 12px;
        padding: 8px 0 16px 0; border-bottom: 1px solid #E6EAF2; margin-bottom: 16px;
      }
      .demografy-logo { font-weight: 700; font-size: 22px; color: #0B1F3A; }
      .demografy-sub  { color: #556680; font-size: 14px; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="demografy-header">
      <div class="demografy-logo">Demografy · Insights</div>
      <div class="demografy-sub">Ask questions about your KPIs in plain English.</div>
    </div>
    """,
    unsafe_allow_html=True,
)


# ── Agent & client singletons (Streamlit cached) ───────────────────────────
@st.cache_resource(show_spinner="Booting the Insights agent…")
def _agent():
    return build_agent()


@st.cache_resource
def _settings():
    return get_settings()


@st.cache_resource
def _bq():
    return get_bq_client()


# ── Session state defaults ─────────────────────────────────────────────────
if "customer" not in st.session_state:
    st.session_state.customer = None
if "messages" not in st.session_state:
    st.session_state.messages = []  # list[dict{role, content, sql?, df?}]


# ── Sidebar: auth + quota ──────────────────────────────────────────────────
with st.sidebar:
    st.subheader("Account")
    if st.session_state.customer is None:
        user_id = st.text_input("User ID", key="login_user_id")
        if st.button("Sign in", type="primary", use_container_width=True):
            try:
                st.session_state.customer = authenticate(user_id.strip())
                st.rerun()
            except QuotaExceededError as exc:
                st.error(str(exc))
            except AuthError as exc:
                st.error(str(exc))
    else:
        c: Customer = st.session_state.customer
        st.success(f"Signed in as **{c.user_id}**")
        st.caption(f"Tier: `{c.tier}`")
        if c.quota == -1:
            st.caption("Questions remaining: ∞")
        else:
            st.progress(min(c.questions_this_month / c.quota, 1.0))
            st.caption(f"{c.questions_this_month}/{c.quota} questions used this month")
        if st.button("Sign out", use_container_width=True):
            st.session_state.customer = None
            st.session_state.messages = []
            st.rerun()

    st.divider()
    st.subheader("Debug")
    st.caption(f"Project: `{_settings().gcp_project_id}`")
    st.caption(f"View: `{_settings().bq_master_view}`")


# ── Gate: block chat UI until authenticated ────────────────────────────────
if st.session_state.customer is None:
    st.info("Sign in on the left to start asking questions.")
    st.stop()

customer: Customer = st.session_state.customer


# ── Render prior messages ──────────────────────────────────────────────────
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("sql"):
            with st.expander("SQL used"):
                st.code(msg["sql"], language="sql")
        if msg.get("df") is not None:
            st.dataframe(msg["df"], use_container_width=True)
            fig = maybe_build_chart(msg["df"])
            if fig is not None:
                st.plotly_chart(fig, use_container_width=True)


# ── Chat input ─────────────────────────────────────────────────────────────
question = st.chat_input("Ask about revenue, churn, NPS, customers…")

if question:
    # Re-check quota before invoking the agent (it may have tipped over since login).
    if not customer.has_quota_remaining:
        st.error("You've reached your monthly quota. Upgrade your tier to keep asking.")
        st.stop()

    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Thinking…"):
            history = [
                (m["content"], n["content"])
                for m, n in zip(
                    st.session_state.messages[:-1:2],
                    st.session_state.messages[1::2],
                    strict=False,
                )
                if m["role"] == "user" and n["role"] == "assistant"
            ]
            response: AgentResponse = _agent().ask(
                question, customer=customer, chat_history=history
            )

        st.markdown(response.answer)

        df: pd.DataFrame | None = None
        if response.sql:
            with st.expander("SQL used"):
                st.code(response.sql, language="sql")
            try:
                df = _bq().run_query(response.sql).dataframe
                if not df.empty:
                    st.dataframe(df, use_container_width=True)
                    fig = maybe_build_chart(df)
                    if fig is not None:
                        st.plotly_chart(fig, use_container_width=True)
                    csv = io.StringIO()
                    df.to_csv(csv, index=False)
                    st.download_button(
                        "Download CSV",
                        data=csv.getvalue(),
                        file_name="insights_result.csv",
                        mime="text/csv",
                    )
            except Exception as exc:  # noqa: BLE001 — surfaced inline, not fatal
                logger.warning("Re-running SQL for chart failed: %s", exc)

        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": response.answer,
                "sql": response.sql,
                "df": df,
            }
        )

    if response.ok:
        increment_usage(customer, question)
        # Refresh the in-memory count so the sidebar progress bar updates.
        st.session_state.customer = Customer(
            user_id=customer.user_id,
            tier=customer.tier,
            questions_this_month=customer.questions_this_month + 1,
        )
