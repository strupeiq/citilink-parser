from typing import Any, Dict, Optional
from pydantic import BaseModel
from sqlmodel import Field


class ProductEvent(BaseModel):
    event_type: str
    product_id: int | None = Field(primary_key=True)
    product_title: str
    timestamp: float
    extra_data: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Дополнительные данные события"
    )


class ProductCreate(BaseModel):
    title: str
    price: int
    url: str


class ProductUpdate(ProductCreate):
    title: str
    price: int
    url: str


class Product(ProductUpdate):
    id: int

    class Config:
        from_attributes = True
