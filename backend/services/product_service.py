import json
import re
from pathlib import Path
from typing import Iterable, Optional

from ..models import Product


DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "products.json"
STOP_WORDS = {
    "a", "about", "an", "and", "are", "at", "best", "below", "buy", "can",
    "compare", "do", "for", "find", "give", "has", "have", "help", "i", "in",
    "is", "less", "max", "maximum", "me", "my", "of", "please", "price",
    "product", "products", "recommend", "show", "suggest", "than", "the",
    "these", "this", "to", "two", "under", "up", "what", "which", "with",
    "within", "you",
}
TOKEN_ALIASES = {
    "mobiles": "phone",
    "mobile": "phone",
    "phones": "phone",
    "smartphone": "phone",
    "smartphones": "phone",
    "laptops": "laptop",
    "students": "study",
    "student": "study",
}
PRICE_CEILING_PATTERN = re.compile(
    r"\b(?:under|below|less\s+than|up\s+to|upto|at\s+most|maximum|max|within)"
    r"\s*(?:₹|rs\.?\s*|inr\s*)?([\d,]+(?:\.\d+)?)\s*(k|thousand)?\b",
    re.IGNORECASE,
)


def _normalized_tokens(text: str) -> set[str]:
    tokens = set(re.findall(r"[a-z0-9]+", text.lower()))
    normalized = {
        TOKEN_ALIASES.get(token, token)
        for token in tokens
        if token not in STOP_WORDS and not token.isdigit()
    }
    return normalized


def extract_price_ceiling(text: str) -> float | None:
    match = PRICE_CEILING_PATTERN.search(text)
    if not match:
        return None
    amount = float(match.group(1).replace(",", ""))
    if match.group(2):
        amount *= 1000
    return amount


class ProductService:
    def __init__(self, data_file: Path = DATA_FILE):
        self.data_file = data_file
        self._products: list[Product] = []
        self.reload()

    def reload(self) -> None:
        if not self.data_file.exists():
            raise RuntimeError("Product catalogue is missing")
        with self.data_file.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, list) or not data:
            raise RuntimeError("Product catalogue is empty")
        self._products = [Product.model_validate(item) for item in data]

    def list_products(
        self,
        search: Optional[str] = None,
        category: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        sort: Optional[str] = None,
    ) -> list[Product]:
        products = self._products
        if category:
            products = [p for p in products if p.category.lower() == category.lower()]
        if min_price is not None:
            products = [p for p in products if p.price >= min_price]
        if max_price is not None:
            products = [p for p in products if p.price <= max_price]
        if search:
            needle = search.lower()
            products = [
                p for p in products
                if needle in p.name.lower()
                or needle in p.description.lower()
                or needle in p.category.lower()
                or any(needle in str(value).lower() for value in p.specifications.values())
            ]
        if sort == "price_asc":
            products = sorted(products, key=lambda p: p.price)
        elif sort == "price_desc":
            products = sorted(products, key=lambda p: (-p.price))
        return products

    def get_product(self, product_id: int) -> Optional[Product]:
        return next((p for p in self._products if p.id == product_id), None)

    def get_products(self, product_ids: Iterable[int]) -> list[Product]:
        unique_ids = list(dict.fromkeys(product_ids))
        by_id = {p.id: p for p in self._products}
        return [by_id[product_id] for product_id in unique_ids if product_id in by_id]

    def categories(self) -> list[str]:
        return sorted({p.category for p in self._products})

    def retrieve_relevant(self, text: str, limit: int) -> list[Product]:
        terms = _normalized_tokens(text)
        price_ceiling = extract_price_ceiling(text)
        category_terms = set().union(
            *(_normalized_tokens(category) for category in self.categories())
        )
        requested_categories = terms & category_terms
        all_name_terms = set().union(
            *(_normalized_tokens(product.name) for product in self._products)
        )
        explicit_name_terms = (terms & all_name_terms) - requested_categories
        ranked: list[tuple[int, Product]] = []
        for product in self._products:
            if price_ceiling is not None and product.price > price_ceiling:
                continue
            name_tokens = _normalized_tokens(product.name)
            category_tokens = _normalized_tokens(product.category)
            if requested_categories and not requested_categories & category_tokens:
                continue
            if explicit_name_terms and not explicit_name_terms & name_tokens:
                continue
            description_tokens = _normalized_tokens(product.description)
            specification_tokens = _normalized_tokens(
                " ".join(
                    f"{key} {value}"
                    for key, value in product.specifications.items()
                )
            )
            score = (
                4 * len(terms & name_tokens)
                + 5 * len(terms & category_tokens)
                + 2 * len(terms & description_tokens)
                + len(terms & specification_tokens)
            )
            if score >= 2:
                ranked.append((score, product))
            elif not terms:
                ranked.append((0, product))
        ranked.sort(key=lambda item: (-item[0], -item[1].rating))
        return [product for _, product in ranked[:limit]]