"""Optional chart generation (Week 3 stretch).

If the agent returned a DataFrame-shaped SQL result, we try to infer a sensible
Plotly chart for the Streamlit UI. Keep the heuristics conservative — a bad
chart is worse than no chart.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.express as px


def maybe_build_chart(df: pd.DataFrame | None) -> Any | None:
    """Return a Plotly figure for ``df`` or ``None`` if none fits.

    Heuristics:
      * 0 or 1 rows → no chart.
      * A date column + one numeric column → line chart.
      * Two numeric columns, no date → scatter.
      * One categorical + one numeric → bar.
    """
    if df is None or len(df) < 2:
        return None

    date_cols = [c for c in df.columns if pd.api.types.is_datetime64_any_dtype(df[c])]
    numeric_cols = df.select_dtypes(include="number").columns.tolist()
    other_cols = [c for c in df.columns if c not in date_cols + numeric_cols]

    if date_cols and numeric_cols:
        return px.line(df, x=date_cols[0], y=numeric_cols[0], markers=True)
    if len(numeric_cols) >= 2:
        return px.scatter(df, x=numeric_cols[0], y=numeric_cols[1])
    if other_cols and numeric_cols:
        return px.bar(df, x=other_cols[0], y=numeric_cols[0])
    return None
