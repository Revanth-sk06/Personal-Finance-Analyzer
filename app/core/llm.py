"""
app/core/llm.py — Abstraction layer for LLM providers.
"""

from typing import Any

from app.config import get_settings


def get_llm_model() -> Any:
    """
    Factory method to return a Phidata Model instance based on configuration.
    Supports Claude (default), Gemini, and OpenAI.
    """
    settings = get_settings()

    if settings.llm_provider == "gemini":
        from phi.model.google import Gemini

        if not settings.google_api_key:
            raise ValueError("GOOGLE_API_KEY must be set when llm_provider is 'gemini'")
        return Gemini(
            id=settings.llm_model_name,
            api_key=settings.google_api_key,
        )

    elif settings.llm_provider == "openai":
        from phi.model.openai import OpenAIChat

        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY must be set when llm_provider is 'openai'")
        return OpenAIChat(
            id=settings.llm_model_name,
            api_key=settings.openai_api_key,
            max_tokens=settings.llm_max_tokens,
            temperature=settings.llm_temperature,
        )

    else:
        # Default to Claude
        from phi.model.anthropic import Claude

        if not settings.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY must be set when llm_provider is 'claude'")
        return Claude(
            id=settings.llm_model_name,
            api_key=settings.anthropic_api_key,
            max_tokens=settings.llm_max_tokens,
            temperature=settings.llm_temperature,
        )
