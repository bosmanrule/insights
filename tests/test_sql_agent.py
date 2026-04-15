"""Unit tests for :mod:`src.agent.sql_agent` that don't hit Gemini or BigQuery."""

from __future__ import annotations

from unittest.mock import MagicMock

from src.agent import sql_agent
from src.agent.sql_agent import AgentResponse, InsightsAgent
from src.auth.rbac import Customer
from src.bq.client import BigQueryError, QueryTimeoutError


def _customer() -> Customer:
    return Customer(user_id="alice", tier="pro", questions_this_month=0)


def test_ok_response_extracts_answer_and_sql() -> None:
    executor = MagicMock()

    class _Action:
        tool = "sql_db_query"
        tool_input = "SELECT SUM(kpi_1_val) FROM `v`"

    executor.invoke.return_value = {
        "output": "Revenue was $120,000.",
        "intermediate_steps": [(_Action(), "some-observation")],
    }
    agent = InsightsAgent(executor)
    resp = agent.ask("What was revenue?", customer=_customer())
    assert resp.ok
    assert "120,000" in resp.answer
    assert resp.sql and resp.sql.startswith("SELECT SUM(kpi_1_val)")


def test_empty_output_yields_empty_response() -> None:
    executor = MagicMock()
    executor.invoke.return_value = {"output": "", "intermediate_steps": []}
    agent = InsightsAgent(executor)
    resp = agent.ask("q", customer=_customer())
    assert not resp.ok
    assert resp.error == "empty"


def test_timeout_is_handled_gracefully() -> None:
    executor = MagicMock()
    executor.invoke.side_effect = QueryTimeoutError("slow")
    agent = InsightsAgent(executor)
    resp = agent.ask("q", customer=_customer())
    assert resp.error == "timeout"
    assert "too long" in resp.answer.lower()


def test_bigquery_error_is_handled() -> None:
    executor = MagicMock()
    executor.invoke.side_effect = BigQueryError("boom")
    agent = InsightsAgent(executor)
    resp = agent.ask("q", customer=_customer())
    assert resp.error.startswith("bigquery:")


def test_unexpected_error_is_caught() -> None:
    executor = MagicMock()
    executor.invoke.side_effect = RuntimeError("wat")
    agent = InsightsAgent(executor)
    resp = agent.ask("q", customer=_customer())
    assert resp.error.startswith("unexpected:")


def test_trace_metadata_includes_tier() -> None:
    customer = _customer()
    meta = sql_agent._trace_metadata(customer)
    assert meta["user_id"] == "alice"
    assert meta["tier"] == "pro"


def test_trace_metadata_anonymous_when_no_customer() -> None:
    meta = sql_agent._trace_metadata(None)
    assert meta == {"auth": "anonymous"}


def test_agent_response_dataclass_defaults() -> None:
    r = AgentResponse(answer="ok")
    assert r.ok
    assert r.sql is None
    assert r.metadata == {}
