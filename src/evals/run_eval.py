"""CLI entry point: ``python -m src.evals.run_eval``.

Loads the JSONL golden dataset, uploads/refreshes it in LangSmith, then runs
the agent against it with the correctness + faithfulness judges attached.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from langsmith import Client
from langsmith.evaluation import evaluate

from src.agent.sql_agent import build_agent
from src.config import get_settings
from src.evals.judge import make_correctness_evaluator, make_faithfulness_evaluator
from src.utils.logging import get_logger

logger = get_logger(__name__)

DATASET_NAME = "insights-golden"
GOLDEN_PATH = Path(__file__).with_name("golden.jsonl")


def load_golden() -> list[dict[str, Any]]:
    """Load the JSONL golden dataset from disk."""
    with GOLDEN_PATH.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def ensure_dataset(client: Client) -> None:
    """Create or refresh the LangSmith dataset from disk."""
    examples = load_golden()
    try:
        dataset = client.read_dataset(dataset_name=DATASET_NAME)
    except Exception:  # noqa: BLE001 — SDK raises a variety of errors
        dataset = client.create_dataset(
            dataset_name=DATASET_NAME,
            description="Golden Q→SQL dataset for the Insights assistant.",
        )

    existing = {ex.inputs.get("question") for ex in client.list_examples(dataset_id=dataset.id)}
    new_examples = [ex for ex in examples if ex["question"] not in existing]
    if not new_examples:
        logger.info("Dataset %s already up to date (%d examples).", DATASET_NAME, len(examples))
        return

    client.create_examples(
        inputs=[{"question": ex["question"]} for ex in new_examples],
        outputs=[
            {
                "expected_sql_contains": ex["expected_sql_contains"],
                "expected_answer_contains": ex["expected_answer_contains"],
                "tags": ex.get("tags", []),
            }
            for ex in new_examples
        ],
        dataset_id=dataset.id,
    )
    logger.info("Added %d new example(s) to %s", len(new_examples), DATASET_NAME)


def _agent_target(agent):  # type: ignore[no-untyped-def]
    def _run(inputs: dict[str, Any]) -> dict[str, Any]:
        response = agent.ask(inputs["question"])
        return {"answer": response.answer, "sql": response.sql, "error": response.error}

    return _run


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the Insights eval harness.")
    parser.add_argument("--experiment", default=None, help="LangSmith experiment name")
    parser.add_argument("--concurrency", type=int, default=2)
    args = parser.parse_args()

    settings = get_settings()
    logger.info("Running eval against project=%s", settings.langchain_project)

    client = Client()
    ensure_dataset(client)

    agent = build_agent()
    results = evaluate(
        _agent_target(agent),
        data=DATASET_NAME,
        evaluators=[make_correctness_evaluator(), make_faithfulness_evaluator()],
        experiment_prefix=args.experiment or "insights-eval",
        max_concurrency=args.concurrency,
    )
    logger.info("Eval complete: %s", results)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
