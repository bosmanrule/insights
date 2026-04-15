"""Schema introspection helpers for ``a_master_view``.

Used by ``notebooks/01_explore_master_view.ipynb`` and by the prompt builder
to keep the few-shot exemplars grounded in the real schema.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from src.bq.client import BigQueryClient, get_bq_client
from src.config import get_settings


@dataclass(frozen=True)
class ColumnProfile:
    """Summary statistics for a single column."""

    name: str
    type: str
    n_null: int
    n_distinct: int | None
    min_val: float | str | None
    max_val: float | str | None


def profile_master_view(client: BigQueryClient | None = None) -> pd.DataFrame:
    """Return a one-row-per-column profile of the master view.

    Columns: ``name, type, n_null, n_distinct, min_val, max_val``.
    """
    client = client or get_bq_client()
    settings = get_settings()
    fqn = settings.master_view_fqn

    schema = client.schema(fqn)
    rows: list[dict] = []
    for field in schema:
        is_numeric = field.field_type in {"INT64", "INTEGER", "FLOAT", "FLOAT64", "NUMERIC"}
        # Keep the profiling query cheap — distinct counts use APPROX_COUNT_DISTINCT.
        sql = f"""
            SELECT
              COUNTIF({field.name} IS NULL) AS n_null,
              APPROX_COUNT_DISTINCT({field.name}) AS n_distinct
              {", MIN(" + field.name + ") AS min_val, MAX(" + field.name + ") AS max_val" if is_numeric else ""}
            FROM `{fqn}`
        """
        res = client.run_query(sql).dataframe.iloc[0].to_dict()
        rows.append(
            {
                "name": field.name,
                "type": field.field_type,
                "n_null": int(res.get("n_null", 0) or 0),
                "n_distinct": int(res.get("n_distinct", 0) or 0),
                "min_val": res.get("min_val"),
                "max_val": res.get("max_val"),
            }
        )
    return pd.DataFrame(rows)


def kpi_columns(client: BigQueryClient | None = None) -> list[str]:
    """Return all ``kpi_<N>_val`` column names present on the master view."""
    client = client or get_bq_client()
    settings = get_settings()
    return [
        field.name
        for field in client.schema(settings.master_view_fqn)
        if field.name.startswith("kpi_") and field.name.endswith("_val")
    ]
