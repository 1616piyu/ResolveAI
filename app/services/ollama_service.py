
import json
import logging
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.config import settings

logger = logging.getLogger(__name__)


class OllamaRateLimitError(RuntimeError):
    """Ollama returned a rate-limit response."""

    pass


class OllamaRequestError(RuntimeError):
    """Raised when local Ollama inference fails."""

    pass


def generate_ollama_response(prompt: str) -> str:
    """Generate a JSON-formatted investigation response using Ollama."""

    if not prompt or not prompt.strip():
        raise ValueError("Prompt cannot be empty.")

    settings.validate_ollama_config()

    endpoint = (
        settings.OLLAMA_BASE_URL.rstrip("/") + "/api/chat"
    )

    payload = {
        "model": settings.OLLAMA_MODEL,
        "messages": [
            {
                "role": "user",
                "content": prompt,
            }
        ],
        "format": "json",
        "stream": False,
        "options": {
            "temperature": 0.2,
            "num_predict": 2048,
        },
    }

    request = Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        logger.info(
            "Sending investigation to Ollama model: %s",
            settings.OLLAMA_MODEL,
        )

        with urlopen(request, timeout=180) as response:
            result = json.loads(
                response.read().decode("utf-8")
            )

        output = result.get("message", {}).get("content", "")

        if not output or not output.strip():
            raise OllamaRequestError(
                "Ollama returned an empty response."
            )

        logger.info("Ollama inference completed successfully.")

        return output.strip()

    except HTTPError as exc:
        logger.exception("Ollama HTTP error: %s", exc.code)

        if exc.code == 429:
            raise OllamaRateLimitError(
                "Ollama returned HTTP 429."
            ) from exc

        raise OllamaRequestError(
            f"Ollama returned HTTP {exc.code}."
        ) from exc

    except URLError as exc:
        logger.exception("Ollama connection failed.")

        raise OllamaRequestError(
            "Cannot connect to Ollama. Check that Ollama is running."
        ) from exc

    except TimeoutError as exc:
        logger.exception("Ollama request timed out.")

        raise OllamaRequestError(
            "Ollama inference timed out."
        ) from exc

    except (OllamaRequestError, OllamaRateLimitError):
        raise

    except Exception as exc:
        logger.exception("Unexpected Ollama error.")

        raise OllamaRequestError(
            f"Ollama inference failed: {type(exc).__name__}"
        ) from exc
