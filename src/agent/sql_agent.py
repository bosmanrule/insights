"""LangChain SQL agent wired to BigQuery + Gemini 2.5.

The agent is restricted to the master view (see :func:`build_agent`) and wraps
execution in a graceful error handler that distinguishes between malformed
SQL, empty results, and hard BigQuery failures.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from langchain_community.agent_toolkits.sql.base import create_sql_agent
from langchain_community.agent_toolkits.sql.toolkit import SQLDatabaseToolkit
from langchain_community.utilities import SQLDatabase
from langchain_core.messages import AIMessage, HumanMessage
from langsmith import traceable

from src.agent.llm import get_agent_llm
from src.agent.prompt import build_chat_prompt
from src.auth.rbac import Customer
from src.bq.client import BigQueryError, QueryTimeoutError
from src.config import get_settings
from src.utils.logging import get_logger

logger = get_logger(__name__)


@dataclass
class AgentResponse:
    """Structured response returned from :meth:`InsightsAgent.ask`."""

    answer: str
    sql: str | None = None
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.error is None


class InsightsAgent:
    """Thin façade over LangChain's SQL agent with guard-rails."""

    def __init__(self, executor: Any) -> None:
        self._executor = executor

    @traceable(name="insights.ask", run_type="chain")
    def ask(
        self,
        question: str,
        *,
        customer: Customer | None = None,
        chat_history: list[tuple[str, str]] | None = None,
    ) -> AgentResponse:
        """Answer ``question`` using the SQL agent.

        Args:
            question: The natural-language question.
            customer: Authenticated principal — attached to the LangSmith trace
                metadata for per-user/per-tier analytics.
            chat_history: Optional list of ``(human, ai)`` pairs for follow-ups.
        """
        messages = _history_to_messages(chat_history or [])
        try:
            result = self._executor.invoke(
                {"input": question, "chat_history": messages},
                config={
                    "metadata": _trace_metadata(customer),
                    "tags": ["insights", f"tier:{customer.tier}" if customer else "anon"],
                },
            )
        except QueryTimeoutError as exc:
            logger.warning("Query timeout for question=%r: %s", question, exc)
            return AgentResponse(
                answer="That query took too long to run. Try narrowing the date range or filters.",
                error="timeout",
            )
        except BigQueryError as exc:
            logger.exception("BigQuery error for question=%r", question)
            return AgentResponse(
                answer="I ran into a database error. Please rephrase or try a simpler question.",
                error=f"bigquery:{exc}",
            )
        except Exception as exc:  # noqa: BLE001 — last-resort guard
            logger.exception("Agent failed for question=%r", question)
            return AgentResponse(
                answer="Sorry, something went wrong while answering that question.",
                error=f"unexpected:{exc}",
            )

        answer = _extract_answer(result)
        sql = _extract_sql(result)
        if not answer:
            return AgentResponse(
                answer="No records match that query.",
                sql=sql,
                error="empty",
            )
        return AgentResponse(answer=answer, sql=sql, metadata={"raw": result})


def build_agent() -> InsightsAgent:
    """Construct the full :class:`InsightsAgent`.

    Restricts the agent's SQL surface to ``a_master_view`` via
    ``include_tables`` and plugs in our custom chat prompt.
    """
    settings = get_settings()
    db = SQLDatabase.from_uri(
        settings.sqlalchemy_uri,
        include_tables=[settings.bq_master_view],
        sample_rows_in_table_info=3,
    )
    toolkit = SQLDatabaseToolkit(db=db, llm=get_agent_llm())
    executor = create_sql_agent(
        llm=get_agent_llm(),
        toolkit=toolkit,
        prompt=build_chat_prompt(),
        agent_type="tool-calling",
        handle_parsing_errors=True,
        max_iterations=8,
        verbose=False,
    )
    return InsightsAgent(executor)


def _history_to_messages(history: list[tuple[str, str]]) -> list[HumanMessage | AIMessage]:
    msgs: list[HumanMessage | AIMessage] = []
    for human, ai in history:
        if human:
            msgs.append(HumanMessage(content=human))
        if ai:
            msgs.append(AIMessage(content=ai))
    return msgs


def _trace_metadata(customer: Customer | None) -> dict[str, Any]:
    if customer is None:
        return {"auth": "anonymous"}
    return {
        "user_id": customer.user_id,
        "tier": customer.tier,
        "questions_this_month": customer.questions_this_month,
    }


def _extract_answer(result: dict[str, Any]) -> str:
    """Pull the final text answer out of a LangChain agent result dict."""
    output = result.get("output") or result.get("answer") or ""
    if isinstance(output, str):
        return output.strip()
    if isinstance(output, list) and output:
        # Gemini sometimes returns a list of content parts.
        return str(output[0]).strip()
    return str(output).strip()


def _extract_sql(result: dict[str, Any]) -> str | None:
    """Best-effort SQL extraction from agent intermediate steps."""
    steps = result.get("intermediate_steps") or []
    for step in reversed(steps):
        try:
            action, _observation = step
            tool = getattr(action, "tool", "") or ""
            if "sql" in tool.lower():
                tool_input = getattr(action, "tool_input", "")
                if isinstance(tool_input, dict):
                    sql = tool_input.get("query") or tool_input.get("sql") or ""
                else:
                    sql = str(tool_input)
                if sql:
                    return sql.strip()
        except (TypeError, ValueError):
            continue
    return None
