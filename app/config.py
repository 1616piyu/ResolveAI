
import os

from dotenv import load_dotenv

load_dotenv()


class Settings:
    """Central configuration for ResolveAI AI providers."""

    # -----------------------------------------
    # Active AI provider
    # -----------------------------------------

    AI_PROVIDER: str = os.getenv(
        "AI_PROVIDER",
        "ollama",
    ).strip().lower()

    # -----------------------------------------
    # Ollama configuration
    # -----------------------------------------

    OLLAMA_BASE_URL: str = os.getenv(
        "OLLAMA_BASE_URL",
        "http://127.0.0.1:11434",
    )

    OLLAMA_MODEL: str = os.getenv(
        "OLLAMA_MODEL",
        "qwen2.5:1.5b",
    )

    OLLAMA_TIMEOUT: int = int(
        os.getenv("OLLAMA_TIMEOUT", "180")
    )

    # -----------------------------------------
    # Gemini configuration
    # -----------------------------------------

    GEMINI_API_KEY: str = os.getenv(
        "GEMINI_API_KEY",
        "",
    )

    GEMINI_MODEL: str = os.getenv(
        "GEMINI_MODEL",
        "gemini-3.5-flash-lite",
    )

    GEMINI_TIMEOUT: int = int(
        os.getenv("GEMINI_TIMEOUT", "60")
    )

    # -----------------------------------------
    # Provider validation
    # -----------------------------------------

    def validate_ollama_config(self):
        if not self.OLLAMA_BASE_URL:
            raise ValueError(
                "OLLAMA_BASE_URL is missing."
            )

        if not self.OLLAMA_MODEL:
            raise ValueError(
                "OLLAMA_MODEL is missing."
            )

    def validate_gemini_config(self):
        if not self.GEMINI_API_KEY:
            raise ValueError(
                "GEMINI_API_KEY is missing."
            )

        if not self.GEMINI_MODEL:
            raise ValueError(
                "GEMINI_MODEL is missing."
            )

    def validate_provider(self):
        if self.AI_PROVIDER not in ("ollama", "gemini"):
            raise ValueError(
                "AI_PROVIDER must be either 'ollama' or 'gemini'."
            )

        if self.AI_PROVIDER == "ollama":
            self.validate_ollama_config()

        elif self.AI_PROVIDER == "gemini":
            self.validate_gemini_config()


settings = Settings()