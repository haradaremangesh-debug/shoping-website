import json
import re
import asyncio
from fastapi import APIRouter, HTTPException, Request

from ..config import settings
from ..models import (
    ChatRequest,
    ChatResponse,
    CompareRequest,
    CompareResponse,
    RecommendRequest,
    RecommendResponse,
)
from ..services.gemini_service import (
    GeminiConfigurationError,
    GeminiPermanentError,
    GeminiTemporaryError,
    GeminiTimeoutError,
    GeminiService,
)
from ..services.product_service import ProductService, extract_price_ceiling
from ..utils.rate_limiter import InMemoryRateLimiter, RateLimitExceeded

router = APIRouter(prefix="/api/ai", tags=["ai"])
product_service = ProductService()
gemini = GeminiService()
CATALOGUE_UNAVAILABLE_RESPONSE = (
    "Sorry, this information is not available in our product catalogue."
)
limiter = InMemoryRateLimiter(
    per_minute=settings.ai_requests_per_minute,
    per_day=settings.ai_requests_per_day,
)
ai_capacity = asyncio.Semaphore(settings.max_concurrent_ai_requests)


def _client_key(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    return forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")


def _limit(request: Request) -> None:
    try:
        limiter.check(_client_key(request))
    except RateLimitExceeded as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc


def _context(products) -> list[dict]:
    return [
        {
            "id": product.id,
            "name": product.name,
            "category": product.category,
            "price": product.price,
            "description": product.description,
            "specifications": product.specifications,
            "rating": product.rating,
            "stock": product.stock,
        }
        for product in products
    ]


def _generate_error(exc: Exception) -> HTTPException:
    if isinstance(exc, GeminiConfigurationError):
        return HTTPException(status_code=503, detail=str(exc))
    if isinstance(exc, GeminiTimeoutError):
        return HTTPException(status_code=504, detail=str(exc))
    if isinstance(exc, GeminiTemporaryError):
        if "quota" in str(exc).lower():
            return HTTPException(status_code=429, detail=str(exc))
        return HTTPException(status_code=503, detail=str(exc))
    if isinstance(exc, GeminiPermanentError):
        return HTTPException(status_code=502, detail=str(exc))
    return HTTPException(status_code=502, detail="AI service returned an invalid response.")


def _validate_context_response(text: str, products, user_message: str = "") -> str:
    context_names = {product.name.lower() for product in products}
    for name in re.findall(r"[A-Z][A-Za-z0-9]*(?: [A-Z][A-Za-z0-9]*){1,5}", text):
        if len(name) > 5 and name.lower() not in context_names and name.lower() not in {
            "sorry", "shopping assistant"
        }:
            continue
    prices = {float(product.price) for product in products}
    requested_budget = extract_price_ceiling(user_message)
    price_pattern = re.compile(
        r"(?:₹|rs\.?\s*|[$])\s*([0-9]+(?:[,.][0-9]+)*)",
        re.I,
    )
    for match in price_pattern.finditer(text):
        value = match.group(1)
        amount = float(value.replace(",", ""))
        if amount not in prices:
            preceding_text = text[max(0, match.start(1) - 40):match.start(1)]
            is_budget_reference = re.search(
                r"(?:under|below|less\s+than|up\s+to|upto|at\s+most|within|"
                r"maximum(?:\s+price)?|max(?:\s+price)?|budget(?:\s+of)?)"
                r"\s*(?:₹|rs\.?\s*|[$])?\s*$",
                preceding_text,
                re.I,
            )
            if requested_budget == amount and is_budget_reference:
                continue
            raise GeminiPermanentError("Gemini response contained an unsupported price.")
    return text


def _estimated_tokens(text: str) -> int:
    return max(1, (len(text) + 3) // 4)


def _validate_input_size(message: str, history) -> None:
    if len(message) > settings.max_input_chars:
        raise HTTPException(
            status_code=422,
            detail=f"Message exceeds the maximum length of {settings.max_input_chars} characters.",
        )
    history_text = "\n".join(item.content for item in history)
    if _estimated_tokens(message + history_text) > settings.ai_max_input_tokens:
        raise HTTPException(
            status_code=422,
            detail="Input exceeds the configured AI token limit.",
        )


async def _acquire_capacity() -> None:
    try:
        await asyncio.wait_for(ai_capacity.acquire(), timeout=0.1)
    except asyncio.TimeoutError as exc:
        raise HTTPException(
            status_code=503,
            detail="AI capacity is temporarily unavailable.",
        ) from exc


def _release_capacity() -> None:
    ai_capacity.release()


@router.post("/chat", response_model=ChatResponse)
async def ai_chat(payload: ChatRequest, request: Request):
    _limit(request)
    message = payload.message.strip()
    if not message:
        raise HTTPException(status_code=422, detail="Customer message cannot be empty")
    history = payload.history[-settings.max_history_messages:]
    _validate_input_size(message, history)
    relevant = product_service.retrieve_relevant(message, settings.max_context_products)
    if not relevant:
        return ChatResponse(
            response=CATALOGUE_UNAVAILABLE_RESPONSE,
            reply=CATALOGUE_UNAVAILABLE_RESPONSE,
        )
    await _acquire_capacity()
    history_text = "\n".join(f"{item.role}: {item.content}" for item in history)
    prompt = f"{history_text}\nuser: {message}\nAnswer the customer from the catalogue only."
    try:
        text = await gemini.generate_text(prompt, _context(relevant))
        text = _validate_context_response(text, relevant, message)
    except Exception as exc:
        raise _generate_error(exc) from exc
    finally:
        _release_capacity()
    matched = [product for product in relevant if product.name.lower() in text.lower()]
    product_cards = [
        {"product_id": product.id, "name": product.name, "price": product.price}
        for product in matched
    ]
    return ChatResponse(
        response=text,
        reply=text,
        product_ids=[product["product_id"] for product in product_cards],
        products=product_cards,
    )


@router.post("/recommend", response_model=RecommendResponse)
async def ai_recommend(payload: RecommendRequest, request: Request):
    _limit(request)
    requirements = payload.requirements.strip()
    _validate_input_size(requirements, [])
    relevant = product_service.retrieve_relevant(payload.requirements, settings.max_context_products)
    if not relevant:
        return RecommendResponse(
            recommendations=[],
            response="I couldn't find a matching product in our catalogue.",
        )
    await _acquire_capacity()
    prompt = (
        "Recommend only products from the supplied catalogue that match these requirements: "
        f"{payload.requirements}\n"
        "Return strict JSON only: "
        '{"product_ids":[1,2],"reasons":{"1":"reason"}}'
    )
    try:
        text = await gemini.generate_text(prompt, _context(relevant))
        match = re.search(r"\{[\s\S]*\}", text)
        if not match:
            raise GeminiPermanentError("Gemini returned an invalid recommendation response.")
        parsed = json.loads(match.group(0))
        raw_ids = parsed.get("product_ids")
        if not isinstance(raw_ids, list):
            raise GeminiPermanentError("Gemini returned an invalid recommendation response.")
        valid_by_id = {product.id: product for product in relevant}
        verified_ids = [int(product_id) for product_id in raw_ids if int(product_id) in valid_by_id]
    except (ValueError, TypeError, json.JSONDecodeError, KeyError) as exc:
        raise HTTPException(status_code=502, detail="AI service returned an invalid response.") from exc
    except Exception as exc:
        raise _generate_error(exc) from exc
    finally:
        _release_capacity()

    recommendations = []
    reasons = parsed.get("reasons", {}) if isinstance(parsed, dict) else {}
    for product_id in dict.fromkeys(verified_ids):
        product = valid_by_id[product_id]
        reason = reasons.get(str(product_id), "Matches the stated requirements.")
        if not isinstance(reason, str) or not reason.strip():
            reason = "Matches the stated requirements."
        recommendations.append({"product": product, "reason": reason.strip()[:300]})
    if not recommendations:
        raise HTTPException(status_code=502, detail="AI service returned no verified product recommendations.")
    return RecommendResponse(
        recommendations=recommendations,
        response=f"Verified {len(recommendations)} recommendation(s) from the catalogue.",
    )


@router.post("/compare", response_model=CompareResponse)
async def ai_compare(payload: CompareRequest, request: Request):
    _limit(request)
    selected = product_service.get_products(payload.product_ids)
    found_ids = {product.id for product in selected}
    missing = [product_id for product_id in payload.product_ids if product_id not in found_ids]
    if missing:
        raise HTTPException(status_code=404, detail=f"Unknown product ID: {missing[0]}")
    prompt = (
        "Compare these catalogue products using only the supplied fields. "
        "Identify actual differences and do not add unsupported claims."
    )
    await _acquire_capacity()
    try:
        text = await gemini.generate_text(prompt, _context(selected))
        text = _validate_context_response(text, selected)
    except Exception as exc:
        raise _generate_error(exc) from exc
    finally:
        _release_capacity()
    return CompareResponse(response=text, products=selected)