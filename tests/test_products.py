from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_product_listing():
    response = client.get("/api/products")
    assert response.status_code == 200
    assert len(response.json()) >= 15


def test_product_search():
    response = client.get("/api/products", params={"search": "laptop"})
    assert response.status_code == 200
    assert response.json()
    assert all("laptop" in item["name"].lower() or "laptop" in item["description"].lower() for item in response.json())


def test_category_filter():
    response = client.get("/api/products", params={"category": "Mobiles"})
    assert response.status_code == 200
    assert response.json()
    assert all(item["category"] == "Mobiles" for item in response.json())


def test_product_detail():
    response = client.get("/api/products/1")
    assert response.status_code == 200
    assert response.json()["id"] == 1


def test_unknown_product():
    response = client.get("/api/products/99999")
    assert response.status_code == 404


def test_price_filter_and_sort():
    response = client.get(
        "/api/products",
        params={"max_price": 5000, "sort": "price_asc"},
    )
    assert response.status_code == 200
    products = response.json()
    assert products
    assert all(item["price"] <= 5000 for item in products)
    assert [item["price"] for item in products] == sorted(
        item["price"] for item in products
    )


def test_ai_retrieval_respects_price_ceiling():
    from backend.services.product_service import ProductService

    products = ProductService().retrieve_relevant("Suggest a smartphone under 25000", 8)

    assert products
    assert all(product.price <= 25000 for product in products)
    assert {product.id for product in products} == {1, 13}


def test_ai_retrieval_returns_products_for_broad_price_query():
    from backend.services.product_service import ProductService

    products = ProductService().retrieve_relevant("Show me products under 2000", 8)

    assert {product.id for product in products} == {11, 15, 16}


def test_ai_retrieval_does_not_match_unrelated_substrings():
    from backend.services.product_service import ProductService

    products = ProductService().retrieve_relevant(
        "Which laptop is best for students?", 8
    )

    assert products
    assert all(product.category == "Laptops" for product in products)


def test_ai_retrieval_respects_named_product_line():
    from backend.services.product_service import ProductService

    products = ProductService().retrieve_relevant(
        "Compare the two Nova smartphones", 8
    )

    assert {product.id for product in products} == {1, 7}