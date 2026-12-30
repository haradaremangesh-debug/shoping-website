from fastapi.testclient import TestClient

from backend.main import app
from backend.routes import ai
from backend.services.gemini_service import GeminiConfigurationError, GeminiTemporaryError

client = TestClient(app)


def test_chat_rejects_empty_input():
    response = client.post("/api/ai/chat", json={"message": "   "})
    assert response.status_code == 422


def test_chat_rejects_oversized_input():
    response = client.post("/api/ai/chat", json={"message": "a" * 2001})
    assert response.status_code == 422


def test_missing_gemini_credentials(monkeypatch):
    async def missing(*args, **kwargs):
        raise GeminiConfigurationError("Gemini API key is missing.")

    monkeypatch.setattr(ai.gemini, "generate_text", missing)
    response = client.post("/api/ai/chat", json={"message": "What laptop has 16GB RAM?"})
    assert response.status_code == 503


def test_gemini_temporary_error(monkeypatch):
    async def unavailable(*args, **kwargs):
        raise GeminiTemporaryError("Gemini service is temporarily unavailable.")

    monkeypatch.setattr(ai.gemini, "generate_text", unavailable)
    response = client.post("/api/ai/chat", json={"message": "What is the price of the Nova X1?"})
    assert response.status_code == 503


def test_chat_returns_catalogue_unavailable_without_calling_gemini(monkeypatch):
    async def unexpected_call(*args, **kwargs):
        raise AssertionError("Gemini should not be called without matching products")

    monkeypatch.setattr(ai.gemini, "generate_text", unexpected_call)

    response = client.post("/api/ai/chat", json={"message": "What is the weather today?"})

    assert response.status_code == 200
    assert response.json()["product_ids"] == []
    assert "not available in our product catalogue" in response.json()["response"]


def test_chat_context_respects_requested_budget(monkeypatch):
    captured_context = []

    async def fake_generate(prompt, context):
        captured_context.extend(context)
        return "The Nova X1 Smartphone is under the requested budget."

    monkeypatch.setattr(ai.gemini, "generate_text", fake_generate)

    response = client.post(
        "/api/ai/chat",
        json={"message": "Suggest a smartphone under 25000"},
    )

    assert response.status_code == 200
    assert {product["id"] for product in captured_context} == {1, 13}
    assert all(product["price"] <= 25000 for product in captured_context)


def test_chat_allows_budget_limit_but_validates_product_prices(monkeypatch):
    async def fake_generate(prompt, context):
        return (
            "Products under ₹2000 include Braided USB-C Cable at ₹599, "
            "Classic Cotton Shirt at ₹1299, and Steam Iron at ₹1899."
        )

    monkeypatch.setattr(ai.gemini, "generate_text", fake_generate)

    response = client.post(
        "/api/ai/chat",
        json={"message": "Show me products under ₹2000"},
    )

    assert response.status_code == 200


def test_chat_rejects_budget_limit_as_product_price(monkeypatch):
    async def fake_generate(prompt, context):
        return "The Braided USB-C Cable costs ₹2000."

    monkeypatch.setattr(ai.gemini, "generate_text", fake_generate)

    response = client.post(
        "/api/ai/chat",
        json={"message": "Show me products under ₹2000"},
    )

    assert response.status_code == 502
    assert response.json()["error"]["message"] == (
        "Gemini response contained an unsupported price."
    )


def test_recommendation_validation(monkeypatch):
    async def fake_generate(*args, **kwargs):
        return '{"product_ids":[1,99999],"reasons":{"1":"Good fit","99999":"Fake"}}'

    monkeypatch.setattr(ai.gemini, "generate_text", fake_generate)
    response = client.post("/api/ai/recommend", json={"requirements": "A smartphone with 128GB storage"})
    assert response.status_code == 200
    data = response.json()
    assert data["recommendations"]
    assert all(item["product"]["id"] != 99999 for item in data["recommendations"])
    assert all(item["product"]["price"] > 0 for item in data["recommendations"])


def test_compare_unknown_product():
    response = client.post("/api/ai/compare", json={"product_ids": [1, 99999]})
    assert response.status_code == 404


def test_compare_mocked(monkeypatch):
    async def fake_generate(*args, **kwargs):
        return "Both are catalogue phones with the specifications shown in the context."

    monkeypatch.setattr(ai.gemini, "generate_text", fake_generate)
    response = client.post("/api/ai/compare", json={"product_ids": [1, 7]})
    assert response.status_code == 200
    assert [item["id"] for item in response.json()["products"]] == [1, 7]