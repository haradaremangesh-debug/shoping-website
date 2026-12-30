import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise RuntimeError(f"Invalid integer value for {name}") from exc


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
    ai_max_input_tokens: int = _int("AI_MAX_INPUT_TOKENS", 3000)
    max_output_tokens: int = _int(
        "AI_MAX_OUTPUT_TOKENS",
        _int("MAX_OUTPUT_TOKENS", 500),
    )
    max_input_chars: int = _int(
        "AI_MAX_MESSAGE_LENGTH",
        _int("MAX_INPUT_CHARS", 1000),
    )
    max_history_messages: int = _int(
        "AI_MAX_HISTORY_MESSAGES",
        _int("MAX_HISTORY_MESSAGES", 6),
    )
    max_context_products: int = _int("MAX_CONTEXT_PRODUCTS", 8)
    ai_requests_per_minute: int = _int(
        "RATE_LIMIT_PER_MINUTE",
        _int("AI_REQUESTS_PER_MINUTE", 10),
    )
    ai_requests_per_day: int = _int("AI_REQUESTS_PER_DAY", 100)
    max_concurrent_ai_requests: int = _int("MAX_CONCURRENT_AI_REQUESTS", 3)
    ai_request_timeout: int = _int("AI_REQUEST_TIMEOUT", 30)
    max_retries: int = _int("MAX_RETRIES", 2)

    @property
    def gemini_configured(self) -> bool:
        key = self.gemini_api_key.strip()
        return bool(key and key != "your_api_key_here")


settings = Settings()