"""Thin wrapper around :class:`google.cloud.bigquery.Client`.

Provides:

* A cached :class:`BigQueryClient` singleton.
* :meth:`BigQueryClient.run_query` with query timeout + safe result conversion.
* :meth:`BigQueryClient.schema` for the master view (used during prompt build).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import pandas as pd
from google.api_core import exceptions as gcp_exc
from google.cloud import bigquery

from src.config import Settings, get_settings
from src.utils.logging import get_logger

logger = get_logger(__name__)


class BigQueryError(RuntimeError):
    """Raised when a query fails in a way the caller should handle."""


class QueryTimeoutError(BigQueryError):
    """Raised when a query exceeds the configured job timeout."""


class EmptyResultError(BigQueryError):
    """Raised when a query succeeds but returns zero rows.

    The agent treats this as a signal to respond with a graceful
    "no data" message instead of hallucinating.
    """


@dataclass(frozen=True)
class QueryResult:
    """Result of a BigQuery job."""

    dataframe: pd.DataFrame
    bytes_processed: int
    job_id: str

    @property
    def row_count(self) -> int:
        return len(self.dataframe)


class BigQueryClient:
    """Encapsulates the BigQuery SDK client + query defaults."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._client = bigquery.Client(
            project=self._settings.gcp_project_id,
            location=self._settings.bq_location,
        )

    @property
    def client(self) -> bigquery.Client:
        return self._client

    def run_query(self, sql: str, *, dry_run: bool = False) -> QueryResult:
        """Execute ``sql`` and return a :class:`QueryResult`.

        Raises:
            QueryTimeoutError: if the job exceeds ``bq_query_timeout_ms``.
            BigQueryError: for any other BigQuery failure.
        """
        job_config = bigquery.QueryJobConfig(
            dry_run=dry_run,
            use_query_cache=True,
            job_timeout_ms=self._settings.bq_query_timeout_ms,
        )
        logger.info("Executing BigQuery job (dry_run=%s): %s", dry_run, sql.strip()[:300])
        try:
            job = self._client.query(sql, job_config=job_config)
            if dry_run:
                return QueryResult(pd.DataFrame(), job.total_bytes_processed or 0, job.job_id or "")
            df = job.result(timeout=self._settings.bq_query_timeout_ms / 1000).to_dataframe(
                create_bqstorage_client=False
            )
        except gcp_exc.DeadlineExceeded as exc:
            raise QueryTimeoutError(
                f"Query exceeded {self._settings.bq_query_timeout_ms}ms timeout"
            ) from exc
        except gcp_exc.GoogleAPIError as exc:
            raise BigQueryError(f"BigQuery error: {exc}") from exc
        return QueryResult(
            dataframe=df,
            bytes_processed=job.total_bytes_processed or 0,
            job_id=job.job_id or "",
        )

    def schema(self, table_fqn: str) -> list[bigquery.SchemaField]:
        """Return the schema for ``table_fqn`` (``project.dataset.table``)."""
        table = self._client.get_table(table_fqn)
        return list(table.schema)

    def column_stats(self, table_fqn: str, column: str) -> dict[str, float | int]:
        """Return basic numeric stats (min/max/avg/nulls) for ``column``.

        Used by the schema exploration notebook and by the README's data
        profiling section.
        """
        sql = f"""
            SELECT
              COUNT(*)                                AS n_total,
              COUNTIF({column} IS NULL)               AS n_null,
              MIN({column})                           AS min_val,
              MAX({column})                           AS max_val,
              AVG({column})                           AS avg_val,
              APPROX_QUANTILES({column}, 4)[OFFSET(2)] AS median_val
            FROM `{table_fqn}`
        """
        result = self.run_query(sql)
        if result.row_count == 0:
            raise EmptyResultError(f"No stats returned for {table_fqn}.{column}")
        row = result.dataframe.iloc[0].to_dict()
        return {k: (None if pd.isna(v) else v) for k, v in row.items()}


@lru_cache(maxsize=1)
def get_bq_client() -> BigQueryClient:
    """Cached :class:`BigQueryClient` accessor."""
    return BigQueryClient()
