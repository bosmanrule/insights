"""LLM-as-judge evaluators used against the LangSmith golden dataset.

We run two independent judgements per example:

* **Correctness** — does the final answer match the expected answer?
* **Faithfulness** — does the generated SQL use the expected shape (right
  columns, right filters)?

Both return a ``{"score": 0|1, "reasoning": str}`` dict so LangSmith can
aggregate them on its dashboard.
"""

from __future__ import annotations

import json
from typing import Any, Callable

from langchain_core.prompts import ChatPromptTemplate

from src.agent.llm import get_judge_llm

_CORRECTNESS_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are grading an analytics assistant. Given the question, the "
            "assistant's final answer, and a set of substrings that must appear "
            "in a correct answer, return a JSON object with keys `score` (1 if "
            "all required substrings are present AND the answer is coherent, "
            "else 0) and `reasoning`.",
        ),
        (
            "human",
            "Question: {question}\n"
            "Assistant answer: {answer}\n"
            "Required substrings: {expected}\n\n"
            "Respond with JSON only.",
        ),
    ]
)

_FAITHFULNESS_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are grading the SQL produced by an analytics assistant. Given "
            "the question, the SQL, and a set of substrings that must appear in "
            "a correct SQL statement, return a JSON object with keys `score` (1 "
            "if all required substrings appear in the SQL, else 0) and "
            "`reasoning`.",
        ),
        (
            "human",
            "Question: {question}\n"
            "SQL: {sql}\n"
            "Required substrings: {expected}\n\n"
            "Respond with JSON only.",
        ),
    ]
)


def _run_judge(prompt: ChatPromptTemplate, **kwargs: Any) -> dict[str, Any]:
    """Invoke the judge LLM and parse its JSON response defensively."""
    chain = prompt | get_judge_llm()
    raw = chain.invoke(kwargs)
    text = raw.content if hasattr(raw, "content") else str(raw)
    # Gemini sometimes wraps JSON in ```json ... ``` fences — strip them.
    text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"score": 0, "reasoning": f"unparseable judge output: {text!r}"}


def make_correctness_evaluator() -> Callable[[dict, dict], dict]:
    """Return a LangSmith-compatible evaluator for answer correctness."""

    def _evaluator(run: dict, example: dict) -> dict:
        answer = (run.get("outputs") or {}).get("answer", "")
        question = (example.get("inputs") or {}).get("question", "")
        expected = (example.get("outputs") or {}).get("expected_answer_contains", [])
        verdict = _run_judge(
            _CORRECTNESS_PROMPT,
            question=question,
            answer=answer,
            expected=", ".join(expected),
        )
        return {
            "key": "correctness",
            "score": int(bool(verdict.get("score"))),
            "comment": verdict.get("reasoning", ""),
        }

    return _evaluator


def make_faithfulness_evaluator() -> Callable[[dict, dict], dict]:
    """Return a LangSmith-compatible evaluator for SQL faithfulness."""

    def _evaluator(run: dict, example: dict) -> dict:
        sql = (run.get("outputs") or {}).get("sql") or ""
        question = (example.get("inputs") or {}).get("question", "")
        expected = (example.get("outputs") or {}).get("expected_sql_contains", [])
        if not sql:
            return {"key": "sql_faithfulness", "score": 0, "comment": "no SQL captured"}
        verdict = _run_judge(
            _FAITHFULNESS_PROMPT,
            question=question,
            sql=sql,
            expected=", ".join(expected),
        )
        return {
            "key": "sql_faithfulness",
            "score": int(bool(verdict.get("score"))),
            "comment": verdict.get("reasoning", ""),
        }

    return _evaluator
