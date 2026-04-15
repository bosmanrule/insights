"""BigQuery integration layer."""

from src.bq.client import BigQueryClient, get_bq_client

__all__ = ["BigQueryClient", "get_bq_client"]
