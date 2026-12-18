"""Pydantic schemas for MongoDB analytics snapshots."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

DateBasis = Literal["order_date", "completion_date"]
SnapshotStatus = Literal["active", "archived"]
OrderStatus = Literal["pending", "completed", "cancelled"]


class AnalyticsSyncRequest(BaseModel):
    from_date: date = Field(alias="from")
    to_date: date = Field(alias="to")
    date_basis: DateBasis = "completion_date"

    model_config = ConfigDict(populate_by_name=True)

    @model_validator(mode="after")
    def validate_date_range(self):
        if self.from_date > self.to_date:
            raise ValueError("'from' date must not be later than 'to' date")
        return self


class AnalyticsPeriod(BaseModel):
    from_date: date = Field(alias="from")
    to_date: date = Field(alias="to")
    date_basis: DateBasis

    model_config = ConfigDict(populate_by_name=True)


class AnalyticsSource(BaseModel):
    database: Literal["mysql"] = "mysql"
    description: str = "Aggregated from Chéri(e) operational data"


class AnalyticsKPIs(BaseModel):
    orders_created_in_period: int = Field(ge=0)
    completed_orders_in_period: int = Field(ge=0)
    gross_sales: int = Field(ge=0)
    units_sold: int = Field(ge=0)


class OrdersByStatus(BaseModel):
    status: OrderStatus
    count: int = Field(ge=0)


class BestSellingProduct(BaseModel):
    product_id: int = Field(gt=0)
    product_name: str
    category_name: str
    occasion: str | None = None
    quantity_sold: int = Field(ge=0)
    sales_value: int = Field(ge=0)


class SalesByOccasion(BaseModel):
    occasion: str
    quantity_sold: int = Field(ge=0)
    sales_value: int = Field(ge=0)


class AnalyticsSnapshotResponse(BaseModel):
    snapshot_id: str
    snapshot_type: Literal["sales_summary"]
    period: AnalyticsPeriod
    generated_at: datetime
    refreshed_at: datetime | None = None
    status: SnapshotStatus
    source: AnalyticsSource
    kpis: AnalyticsKPIs
    orders_by_status: list[OrdersByStatus] = Field(default_factory=list)
    best_selling_products: list[BestSellingProduct] = Field(default_factory=list)
    sales_by_occasion: list[SalesByOccasion] = Field(default_factory=list)
    archived_at: datetime | None = None


class AnalyticsSnapshotListResponse(BaseModel):
    total: int = Field(ge=0)
    items: list[AnalyticsSnapshotResponse]
