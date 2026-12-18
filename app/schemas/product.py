"""Pydantic schemas for the simplified Chéri(e) product API."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ProductCreate(BaseModel):
    category_id: int = Field(gt=0)
    product_code: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=1, max_length=150)
    description: str | None = None
    occasion: str | None = Field(default=None, max_length=80)
    price: int = Field(ge=0)
    stock_qty: int = Field(ge=0)
    is_active: bool = True


class ProductUpdate(BaseModel):
    category_id: int | None = Field(default=None, gt=0)
    product_code: str | None = Field(default=None, min_length=1, max_length=30)
    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = None
    occasion: str | None = Field(default=None, max_length=80)
    price: int | None = Field(default=None, ge=0)
    stock_qty: int | None = Field(default=None, ge=0)
    is_active: bool | None = None

    @model_validator(mode="after")
    def require_at_least_one_field(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")
        return self


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_id: int
    category_id: int
    product_code: str
    name: str
    description: str | None
    occasion: str | None
    price: int
    stock_qty: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ProductListResponse(BaseModel):
    total: int = Field(ge=0)
    items: list[ProductResponse]
