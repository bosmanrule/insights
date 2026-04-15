"""Tests for :mod:`src.evals.judge`.

The judge LLM is mocked — we only verify the scoring logic wraps the verdict
into the LangSmith-compatible shape.
"""

from __future__ import annotations

import json
from unittest.mock import patch

from src.evals import judge


class _Resp:
    def __init__(self, text: str) -> None:
        self.content = text


def test_correctness_passes_when_judge_scores_one() -> None:
    evaluator = judge.make_correctness_evaluator()
    mock_chain = lambda _: _Resp(json.dumps({"score": 1, "reasoning": "looks good"}))  # noqa: E731

    class _FakeChain:
        def invoke(self, kwargs):  # noqa: D401
            return mock_chain(kwargs)

    with patch.object(judge, "_run_judge", return_value={"score": 1, "reasoning": "ok"}):
        result = evaluator(
            run={"outputs": {"answer": "Revenue was $120,000"}},
            example={
                "inputs": {"question": "What was revenue?"},
                "outputs": {"expected_answer_contains": ["$"]},
            },
        )
    assert result["key"] == "correctness"
    assert result["score"] == 1


def test_faithfulness_returns_zero_when_sql_missing() -> None:
    evaluator = judge.make_faithfulness_evaluator()
    result = evaluator(
        run={"outputs": {"sql": None}},
        example={
            "inputs": {"question": "Any question"},
            "outputs": {"expected_sql_contains": ["kpi_1_val"]},
        },
    )
    assert result["key"] == "sql_faithfulness"
    assert result["score"] == 0
    assert "no SQL" in result["comment"].lower()


def test_faithfulness_passes_when_judge_scores_one() -> None:
    evaluator = judge.make_faithfulness_evaluator()
    with patch.object(judge, "_run_judge", return_value={"score": 1, "reasoning": "ok"}):
        result = evaluator(
            run={"outputs": {"sql": "SELECT SUM(kpi_1_val) FROM `v`"}},
            example={
                "inputs": {"question": "Total revenue?"},
                "outputs": {"expected_sql_contains": ["SUM(kpi_1_val)"]},
            },
        )
    assert result["score"] == 1
