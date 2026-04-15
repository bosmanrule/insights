"""Tests for :mod:`src.agent.chart_tool`."""

from __future__ import annotations

import pandas as pd

from src.agent.chart_tool import maybe_build_chart


def test_no_chart_for_empty_dataframe() -> None:
    assert maybe_build_chart(pd.DataFrame()) is None


def test_no_chart_for_single_row() -> None:
    df = pd.DataFrame({"a": [1]})
    assert maybe_build_chart(df) is None


def test_line_chart_for_time_series() -> None:
    df = pd.DataFrame(
        {
            "report_date": pd.to_datetime(["2025-01-01", "2025-02-01", "2025-03-01"]),
            "revenue": [100, 120, 150],
        }
    )
    fig = maybe_build_chart(df)
    assert fig is not None
    assert fig.data[0].type == "scatter"  # plotly express line → scatter mode


def test_bar_chart_for_categorical() -> None:
    df = pd.DataFrame({"segment": ["A", "B", "C"], "value": [10, 20, 30]})
    fig = maybe_build_chart(df)
    assert fig is not None
    assert fig.data[0].type == "bar"
