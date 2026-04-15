"""Structural checks on ``src/evals/golden.jsonl``."""

from __future__ import annotations

import json
from pathlib import Path

GOLDEN_PATH = Path(__file__).resolve().parents[1] / "src" / "evals" / "golden.jsonl"

REQUIRED_KEYS = {
    "id",
    "question",
    "expected_sql_contains",
    "expected_answer_contains",
    "tags",
}


def _load() -> list[dict]:
    with GOLDEN_PATH.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def test_has_ten_examples() -> None:
    assert len(_load()) == 10


def test_examples_have_required_keys() -> None:
    for ex in _load():
        missing = REQUIRED_KEYS - ex.keys()
        assert not missing, f"{ex.get('id')} missing keys: {missing}"


def test_ids_are_unique() -> None:
    ids = [ex["id"] for ex in _load()]
    assert len(ids) == len(set(ids))


def test_difficulty_distribution() -> None:
    tag_counts = {"easy": 0, "medium": 0, "hard": 0}
    for ex in _load():
        for tag in ex["tags"]:
            if tag in tag_counts:
                tag_counts[tag] += 1
    assert tag_counts["easy"] >= 3
    assert tag_counts["medium"] >= 3
    assert tag_counts["hard"] >= 2
