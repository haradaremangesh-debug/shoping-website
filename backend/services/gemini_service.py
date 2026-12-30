import asyncio
import json
import re
from typing import Any

from google import genai
from google.genai import types

from ..config import settings


SYSTEM_INSTRUCTION = (
    "You are a shopping assistant for this e-commerce website. "
    "Use only the supplied catalogue context. Never invent products, prices, "
    "discounts, specifications, stock, reviews, ratings, shipping, return or "
    "payment information. If the answer is missing from the context, say exactly: "
    "\"Sorry, this information is not available in our product catalogue.\" "
    "Do not recommend products outside the supplied catalogue."
)


class GeminiConfigurationError(Exception):
    pass


class GeminiTemporaryError(Exception):
    pass


class GeminiPermanentError(Exception):
    pass


class GeminiTimeoutError(Exception):
    pass


class GeminiService:
    def __init__(self):
        self.settings = settings

    def _client(self):
        if not self.settings.gemini_configured:
            raise GeminiConfigurationError("Gemini API key is missing. Configure GEMINI_API_KEY.")
        return genai.Client(api_key=self.settings.gemini_api_key)

    def _status_code(self, exc: Exception) -> int | None:
        for name in ("status_code", "code"):
            value = getattr(exc, name, None)
            if isinstance(value, int):
                return value
        match = re.search(r"(400|401|403|429|500|502|503|504)", str(exc))
        return int(match.group(1)) if match else None

    def _classify_error(self, exc: Exception) -> Exception:
        status = self._status_code(exc)
        if status in (401, 403):
            return GeminiPermanentError("Gemini authentication failed.")
        if status == 429:
            return GeminiTemporaryError("Gemini quota or rate limit exceeded.")
        if status in (500, 502, 503, 504):
            return GeminiTemporaryError("Gemini service is temporarily unavailable.")
        text = str(exc).lower()
        if "quota" in text or "rate limit" in text:
            return GeminiTemporaryError("Gemini quota or rate limit exceeded.")
        return GeminiPermanentError("Gemini rejected the request.")

    async def generate_text(self, prompt: str, context: list[dict[str, Any]]) -> str:
        client = self._client()
        context_text = json.dumps(context, ensure_ascii=False)
        contents = (
            "CATALOGUE CONTEXT:\n"
            f"{context_text}\n\n"
            "CUSTOMER REQUEST:\n"
            f"{prompt}"
        )
        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            max_output_tokens=self.settings.max_output_tokens,
            temperature=0.2,
        )

        for attempt in range(self.settings.max_retries + 1):
            try:
                operation = client.aio.models.generate_content(
                    model=self.settings.gemini_model,
                    contents=contents,
                    config=config,
                )
                response = await asyncio.wait_for(
                    operation,
                    timeout=self.settings.ai_request_timeout,
                )
                text = getattr(response, "text", None)
                if not text or not text.strip():
                    raise GeminiPermanentError("Gemini returned an empty response.")
                return text.strip()
            except asyncio.TimeoutError as exc:
                if attempt < self.settings.max_retries:
                    await asyncio.sleep(2 ** attempt)
                    continue
                raise GeminiTimeoutError("Gemini request timed out.") from exc
            except GeminiPermanentError:
                raise
            except Exception as exc:
                classified = self._classify_error(exc)
                if isinstance(classified, GeminiTemporaryError) and attempt < self.settings.max_retries:
                    await asyncio.sleep(2 ** attempt)
                    continue
                raise classified from exc