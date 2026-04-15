"""Centralized settings loaded from environment variables.

All runtime configuration flows through :class:`Settings`. Import
:func:`get_settings` to get a cached instance — never read ``os.environ`` in
feature code.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # GCP / BigQuery
    gcp_project_id: str = Field(..., alias="GCP_PROJECT_ID")
    bq_dataset: str = Field("insights", alias="BQ_DATASET")
    bq_master_view: str = Field("a_master_view", alias="BQ_MASTER_VIEW")
    bq_customers_table: str = Field("dev_customers", alias="BQ_CUSTOMERS_TABLE")
    bq_usage_table: str = Field("dev_usage", alias="BQ_USAGE_TABLE")
    bq_location: str = Field("US", alias="BQ_LOCATION")
    bq_query_timeout_ms: int = Field(30_000, alias="BQ_QUERY_TIMEOUT_MS")
    google_application_credentials: str | None = Field(
        None, alias="GOOGLE_APPLICATION_CREDENTIALS"
    )

    # Gemini
    google_api_key: str = Field(..., alias="GOOGLE_API_KEY")
    gemini_agent_model: str = Field("gemini-2.5-pro", alias="GEMINI_AGENT_MODEL")
    gemini_judge_model: str = Field("gemini-2.5-flash", alias="GEMINI_JUDGE_MODEL")

    # LangSmith
    langchain_tracing_v2: bool = Field(True, alias="LANGCHAIN_TRACING_V2")
    langchain_api_key: str | None = Field(None, alias="LANGCHAIN_API_KEY")
    langchain_project: str = Field("insights", alias="LANGCHAIN_PROJECT")
    langchain_endpoint: str = Field(
        "https://api.smith.langchain.com", alias="LANGCHAIN_ENDPOINT"
    )

    # App
    insights_env: str = Field("dev", alias="INSIGHTS_ENV")
    log_level: str = Field("INFO", alias="LOG_LEVEL")

    @property
    def master_view_fqn(self) -> str:
        """Fully-qualified `project.dataset.table` for the master view."""
        return f"{self.gcp_project_id}.{self.bq_dataset}.{self.bq_master_view}"

    @property
    def customers_fqn(self) -> str:
        return f"{self.gcp_project_id}.{self.bq_dataset}.{self.bq_customers_table}"

    @property
    def usage_fqn(self) -> str:
        return f"{self.gcp_project_id}.{self.bq_dataset}.{self.bq_usage_table}"

    @property
    def sqlalchemy_uri(self) -> str:
        """SQLAlchemy URI for LangChain's :class:`SQLDatabase`."""
        return f"bigquery://{self.gcp_project_id}/{self.bq_dataset}"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached :class:`Settings` instance."""
    return Settings()  # type: ignore[call-arg]
