"""Unified LLM factory supporting local Ollama, OpenAI, and Google Gemini via .env."""

from __future__ import annotations

from src.agents.runtime_env import configure_runtime_env

configure_runtime_env()

from crewai import LLM  # noqa: E402
from src.config import get_settings  # noqa: E402


def get_crewai_llm(temperature: float = 0.1) -> LLM:
    """Create a CrewAI LLM configured from .env settings."""
    settings = get_settings()
    provider = settings.llm_provider.strip().lower()

    if provider == "openai":
        return LLM(
            model=settings.openai_model,
            api_key=settings.openai_api_key,
            temperature=temperature,
        )

    if provider == "gemini":
        model_name = settings.gemini_model
        if not model_name.startswith("gemini/"):
            model_name = f"gemini/{model_name}"
        return LLM(
            model=model_name,
            api_key=settings.gemini_api_key,
            temperature=temperature,
        )

    # Default: local Ollama
    model_name = settings.ollama_model
    if not model_name.startswith("ollama/"):
        model_name = f"ollama/{model_name}"
    return LLM(
        model=model_name,
        base_url=settings.ollama_base_url,
        temperature=temperature,
        context_window_size=8192,
    )
