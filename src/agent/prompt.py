"""Prompt assembly: system prompt + few-shot exemplars + user question."""

from __future__ import annotations

from pathlib import Path

import yaml
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from src.config import get_settings

PROMPTS_DIR = Path(__file__).resolve().parents[2] / "prompts"


def load_system_prompt() -> str:
    """Load the raw system prompt and inject the master view name."""
    template = (PROMPTS_DIR / "system.md").read_text(encoding="utf-8")
    settings = get_settings()
    return template.replace("{master_view}", settings.master_view_fqn)


def load_few_shots() -> list[dict[str, str]]:
    """Load few-shot Q→SQL exemplars with the master view name interpolated."""
    raw = yaml.safe_load((PROMPTS_DIR / "few_shots.yaml").read_text(encoding="utf-8"))
    settings = get_settings()
    return [
        {
            "question": item["question"],
            "sql": item["sql"].replace("{master_view}", settings.master_view_fqn).strip(),
        }
        for item in raw
    ]


def format_few_shot_block(examples: list[dict[str, str]]) -> str:
    """Render few-shots as a human-readable Markdown block."""
    parts = ["## Few-shot examples\n"]
    for i, ex in enumerate(examples, start=1):
        parts.append(
            f"**Example {i}**\n"
            f"Question: {ex['question']}\n\n"
            f"SQL:\n```sql\n{ex['sql']}\n```\n"
        )
    return "\n".join(parts)


def build_chat_prompt() -> ChatPromptTemplate:
    """Return the full :class:`ChatPromptTemplate` used by the agent."""
    system = load_system_prompt()
    examples = load_few_shots()
    few_shot_block = format_few_shot_block(examples)

    return ChatPromptTemplate.from_messages(
        [
            ("system", system + "\n\n" + few_shot_block),
            MessagesPlaceholder("chat_history", optional=True),
            ("human", "{input}"),
            MessagesPlaceholder("agent_scratchpad"),
        ]
    )
