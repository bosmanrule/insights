"""Shared pytest fixtures.

Most tests run offline — credentials only matter for the ``@integration``
marker, which ``ci.yml`` skips on forks.
"""

from __future__ import annotations

import os

import pytest


@pytest.fixture(autouse=True)
def _env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Provide sane dummy env vars so :class:`Settings` can load."""
    for key, value in {
        "GCP_PROJECT_ID": "test-project",
        "BQ_DATASET": "insights_test",
        "BQ_MASTER_VIEW": "a_master_view",
        "BQ_CUSTOMERS_TABLE": "dev_customers",
        "BQ_USAGE_TABLE": "dev_usage",
        "GOOGLE_API_KEY": "test-gemini-key",
        "LANGCHAIN_TRACING_V2": "false",
        "LANGCHAIN_API_KEY": "test-langsmith-key",
        "LANGCHAIN_PROJECT": "insights-test",
    }.items():
        monkeypatch.setenv(key, value)
    # Clear the cached Settings singleton between tests.
    from src.config import get_settings

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
    # Also reset the LLM singletons so re-imports see the new env.
    try:
        from src.agent.llm import get_agent_llm, get_judge_llm

        get_agent_llm.cache_clear()
        get_judge_llm.cache_clear()
    except ImportError:
        pass


@pytest.fixture
def skip_if_no_gcp() -> None:
    if not os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
        pytest.skip("GOOGLE_APPLICATION_CREDENTIALS not set")
