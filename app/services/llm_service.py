
import logging

from app.services.ollama_service import (
    generate_ollama_response,
    OllamaRateLimitError,
    OllamaRequestError,
)

from app.services.gemini_service import (
    generate_gemini_response,
    GeminiRateLimitError,
    GeminiRequestError,
)

logger = logging.getLogger(__name__)


def generate_llm_response(prompt: str) -> str:
    """
    Generate an AI response using Ollama first,
    then fall back to Gemini if Ollama is unavailable.
    """

    if not prompt or not prompt.strip():
        raise ValueError("Prompt cannot be empty.")

    try:
        logger.info("Trying Ollama as primary AI provider.")

        return generate_ollama_response(prompt)

    except OllamaRateLimitError as exc:
        logger.warning(
            "Ollama rate limit reached. Trying Gemini: %s",
            exc,
        )

    except OllamaRequestError as exc:
        logger.warning(
            "Ollama request failed. Trying Gemini: %s",
            exc,
        )

    try:
        logger.info("Trying Gemini as fallback AI provider.")

        return generate_gemini_response(prompt)

    except GeminiRateLimitError as exc:
        logger.error("Gemini rate limit reached: %s", exc)

        raise GeminiRateLimitError(
            "Both AI providers are unavailable due to rate limits."
        ) from exc

    except GeminiRequestError as exc:
        logger.exception("Gemini fallback failed.")

        raise GeminiRequestError(
            "Both Ollama and Gemini providers failed. "
            f"Gemini error: {exc}"
        ) from exc