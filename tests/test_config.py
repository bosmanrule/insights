"""Tests for :mod:`src.config`."""

from __future__ import annotations

from src.config import get_settings


def test_settings_loads_from_env() -> None:
    settings = get_settings()
    assert settings.gcp_project_id == "test-project"
    assert settings.bq_master_view == "a_master_view"
    assert settings.gemini_agent_model.startswith("gemini-2.5")


def test_master_view_fqn_is_fully_qualified() -> None:
    settings = get_settings()
    assert settings.master_view_fqn == "test-project.insights_test.a_master_view"


def test_sqlalchemy_uri_shape() -> None:
    settings = get_settings()
    assert settings.sqlalchemy_uri == "bigquery://test-project/insights_test"
