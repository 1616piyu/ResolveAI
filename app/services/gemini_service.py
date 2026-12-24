
import logging

from google import genai
from google.genai import errors

from app.config import settings


logger = logging.getLogger(__name__)


class GeminiRateLimitError(RuntimeError):
    """Raised when Gemini API quota or rate limit is exceeded."""


class GeminiRequestError(RuntimeError):
    """Raised when Gemini API request fails."""


def generate_gemini_response(prompt: str) -> str:
    """Generate an investigation response using Google Gemini."""

    if not prompt or not prompt.strip():
        raise ValueError("Prompt cannot be empty.")

    settings.validate_gemini_config()

    try:
        logger.info(
            "Sending investigation to Gemini model: %s",
            settings.GEMINI_MODEL,
        )

        client = genai.Client(
            api_key=settings.GEMINI_API_KEY,
            http_options={
                "timeout": settings.GEMINI_TIMEOUT * 1000,
            },
        )

        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config={
                "temperature": 0.2,
                "response_mime_type": "application/json",
            },
        )

        output = response.text

        if not output or not output.strip():
            raise GeminiRequestError(
                "Gemini returned an empty response."
            )

        logger.info("Gemini inference completed successfully.")

        return output.strip()

    except errors.APIError as exc:
        status_code = getattr(exc, "code", None)

        logger.exception("Gemini API error: %s", status_code)

        if status_code == 429:
            raise GeminiRateLimitError(
                "Gemini API quota or rate limit exceeded."
            ) from exc

        raise GeminiRequestError(
            f"Gemini API request failed: {status_code}"
        ) from exc

    except (GeminiRateLimitError, GeminiRequestError):
        raise

    except Exception as exc:
        logger.exception(
            "Unexpected Gemini error: %s",
            type(exc).__name__,
        )

        raise GeminiRequestError(
            f"Gemini request failed: {type(exc).__name__}"
        ) from exc
