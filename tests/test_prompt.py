"""Tests for :mod:`src.agent.prompt`."""

from __future__ import annotations

from src.agent.prompt import (
    build_chat_prompt,
    format_few_shot_block,
    load_few_shots,
    load_system_prompt,
)


def test_system_prompt_interpolates_master_view() -> None:
    prompt = load_system_prompt()
    assert "test-project.insights_test.a_master_view" in prompt
    assert "{master_view}" not in prompt


def test_few_shots_cover_all_core_kpis() -> None:
    examples = load_few_shots()
    assert len(examples) >= 10
    sql_blob = "\n".join(ex["sql"] for ex in examples)
    for i in range(1, 11):
        assert f"kpi_{i}_val" in sql_blob, f"missing kpi_{i}_val coverage"


def test_few_shots_reference_real_view() -> None:
    examples = load_few_shots()
    for ex in examples:
        assert "`test-project.insights_test.a_master_view`" in ex["sql"]


def test_format_few_shot_block_renders_markdown() -> None:
    rendered = format_few_shot_block(load_few_shots())
    assert "## Few-shot examples" in rendered
    assert "```sql" in rendered


def test_build_chat_prompt_has_placeholders() -> None:
    template = build_chat_prompt()
    var_names = set(template.input_variables) | set(
        getattr(template, "partial_variables", {}).keys()
    )
    # `input` is required; `chat_history` and `agent_scratchpad` are placeholders.
    assert "input" in var_names
    assert "agent_scratchpad" in var_names
