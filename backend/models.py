from typing import Any, Dict, List, Literal

from pydantic import BaseModel, Field


class Product(BaseModel):
    id: int
    name: str
    category: str
    price: float
    description: str
    specifications: Dict[str, Any]
    rating: float = Field(ge=0, le=5)
    stock: int = Field(ge=0)
    image: str


class ChatHistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=1000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    history: List[ChatHistoryMessage] = Field(default_factory=list, max_length=20)


class ChatResponse(BaseModel):
    response: str
    product_ids: List[int] = Field(default_factory=list)
    success: bool = True
    reply: str = ""
    products: List[Dict[str, Any]] = Field(default_factory=list)


class RecommendRequest(BaseModel):
    requirements: str = Field(min_length=1, max_length=2000)


class Recommendation(BaseModel):
    product: Product
    reason: str


class RecommendResponse(BaseModel):
    recommendations: List[Recommendation]
    response: str


class CompareRequest(BaseModel):
    product_ids: List[int] = Field(min_length=2, max_length=8)


class CompareResponse(BaseModel):
    response: str
    products: List[Product]


class ErrorResponse(BaseModel):
    error: str
    detail: str