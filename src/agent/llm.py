"""Gemini 2.5 model factories for the agent and the eval judge."""

from __future__ import annotations

from functools import lru_cache

from langchain_google_genai import ChatGoogleGenerativeAI

from src.config import get_settings


@lru_cache(maxsize=1)
def get_agent_llm() -> ChatGoogleGenerativeAI:
    """Gemini model used by the SQL agent (deterministic, higher-quality)."""
    settings = get_settings()
    return ChatGoogleGenerativeAI(
        model=settings.gemini_agent_model,
        google_api_key=settings.google_api_key,
        temperature=0.0,
        max_retries=2,
        convert_system_message_to_human=False,
    )


@lru_cache(maxsize=1)
def get_judge_llm() -> ChatGoogleGenerativeAI:
    """Cheaper, faster Gemini model used by the LLM-as-judge evaluator."""
    settings = get_settings()
    return ChatGoogleGenerativeAI(
        model=settings.gemini_judge_model,
        google_api_key=settings.google_api_key,
        temperature=0.0,
        max_retries=2,
    )
