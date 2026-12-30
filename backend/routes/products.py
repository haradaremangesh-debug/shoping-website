from fastapi import APIRouter, HTTPException, Query

from ..models import Product
from ..services.product_service import ProductService

router = APIRouter(prefix="/api/products", tags=["products"])
products = ProductService()


@router.get("", response_model=list[Product])
def list_products(
    search: str | None = Query(default=None, max_length=200),
    category: str | None = Query(default=None, max_length=100),
    min_price: float | None = Query(default=None, ge=0),
    max_price: float | None = Query(default=None, ge=0),
    sort: str | None = Query(default=None, pattern="^(price_asc|price_desc)$"),
):
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(status_code=422, detail="Minimum price cannot exceed maximum price")
    return products.list_products(
        search=search,
        category=category,
        min_price=min_price,
        max_price=max_price,
        sort=sort,
    )


@router.get("/categories", response_model=list[str])
def list_categories():
    return products.categories()


@router.get("/{product_id}", response_model=Product)
def get_product(product_id: int):
    product = products.get_product(product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return product