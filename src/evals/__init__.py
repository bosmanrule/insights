"""Evaluation harness: golden dataset + LLM-as-judge."""

from src.evals.judge import make_correctness_evaluator, make_faithfulness_evaluator

__all__ = ["make_correctness_evaluator", "make_faithfulness_evaluator"]
