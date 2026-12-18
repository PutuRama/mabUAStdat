"""Aggregate simplified MySQL sales data into MongoDB snapshots."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from bson import ObjectId
from pymongo.collection import Collection
from pymongo.errors import PyMongoError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.db.mongodb import mongo_database
from app.models.order import Order, OrderItem
from app.models.product import Product
from app.schemas.analytics import (
    AnalyticsSnapshotListResponse,
    AnalyticsSnapshotResponse,
    AnalyticsSyncRequest,
)

COLLECTION_NAME = "analytics_snapshots"


class AnalyticsNotFoundError(LookupError):
    """Raised when an analytics snapshot does not exist."""


class AnalyticsBusinessError(ValueError):
    """Raised when analytics cannot be generated or updated."""


def _collection() -> Collection:
    collection = mongo_database[COLLECTION_NAME]
    collection.create_index([("status", 1), ("generated_at", -1)])
    collection.create_index([("period.from", 1), ("period.to", 1)])
    return collection


def _range_bounds(start_date: date, end_date: date) -> tuple[datetime, datetime]:
    start = datetime.combine(start_date, time.min)
    end_exclusive = datetime.combine(end_date + timedelta(days=1), time.min)
    return start, end_exclusive


def _snapshot_to_response(document: dict[str, Any]) -> AnalyticsSnapshotResponse:
    payload = {key: value for key, value in document.items() if key != "_id"}
    payload["snapshot_id"] = str(document["_id"])
    return AnalyticsSnapshotResponse.model_validate(payload)


def _build_snapshot(db: Session, request: AnalyticsSyncRequest) -> dict[str, Any]:
    start, end = _range_bounds(request.from_date, request.to_date)

    # Status totals are based on orders created during the requested period.
    all_orders = (
        db.query(Order)
        .filter(Order.ordered_at >= start, Order.ordered_at < end)
        .all()
    )
    status_counts = {"pending": 0, "completed": 0, "cancelled": 0}
    for order in all_orders:
        status_counts[order.status] = status_counts.get(order.status, 0) + 1

    # Sales are based on completed orders, using the selected date basis.
    date_column = (
        Order.ordered_at
        if request.date_basis == "order_date"
        else Order.completed_at
    )
    completed_orders = (
        db.query(Order)
        .filter(
            Order.status == "completed",
            date_column >= start,
            date_column < end,
        )
        .options(
            selectinload(Order.items)
            .joinedload(OrderItem.product)
            .joinedload(Product.category)
        )
        .all()
    )

    gross_sales = 0
    units_sold = 0
    product_totals: dict[int, dict[str, Any]] = {}
    occasion_totals: dict[str, dict[str, int]] = {}

    for order in completed_orders:
        for item in order.items:
            product = item.product
            if product is None:
                continue

            line_total = int(item.quantity) * int(item.unit_price)
            gross_sales += line_total
            units_sold += int(item.quantity)

            product_entry = product_totals.setdefault(
                product.product_id,
                {
                    "product_id": product.product_id,
                    "product_name": product.name,
                    "category_name": product.category.name if product.category else "Uncategorized",
                    "occasion": product.occasion,
                    "quantity_sold": 0,
                    "sales_value": 0,
                },
            )
            product_entry["quantity_sold"] += int(item.quantity)
            product_entry["sales_value"] += line_total

            occasion_name = product.occasion or "Unspecified"
            occasion_entry = occasion_totals.setdefault(
                occasion_name,
                {"occasion": occasion_name, "quantity_sold": 0, "sales_value": 0},
            )
            occasion_entry["quantity_sold"] += int(item.quantity)
            occasion_entry["sales_value"] += line_total

    best_sellers = sorted(
        product_totals.values(),
        key=lambda item: (item["quantity_sold"], item["sales_value"]),
        reverse=True,
    )[:10]
    sales_by_occasion = sorted(
        occasion_totals.values(),
        key=lambda item: item["sales_value"],
        reverse=True,
    )

    now = datetime.now(timezone.utc)
    return {
        "snapshot_type": "sales_summary",
        "period": {
            "from": datetime.combine(request.from_date, time.min),
            "to": datetime.combine(request.to_date, time.min),
            "date_basis": request.date_basis,
        },
        "generated_at": now,
        "refreshed_at": None,
        "status": "active",
        "source": {
            "database": "mysql",
            "description": "Aggregated from Chéri(e) operational data",
        },
        "kpis": {
            "orders_created_in_period": len(all_orders),
            "completed_orders_in_period": len(completed_orders),
            "gross_sales": gross_sales,
            "units_sold": units_sold,
        },
        "orders_by_status": [
            {"status": status, "count": count}
            for status, count in status_counts.items()
        ],
        "best_selling_products": best_sellers,
        "sales_by_occasion": sales_by_occasion,
        "archived_at": None,
    }


def create_analytics_snapshot(
    db: Session,
    request: AnalyticsSyncRequest,
) -> AnalyticsSnapshotResponse:
    document = _build_snapshot(db, request)
    try:
        result = _collection().insert_one(document)
        document["_id"] = result.inserted_id
        return _snapshot_to_response(document)
    except PyMongoError as exc:
        raise AnalyticsBusinessError("Could not save analytics snapshot to MongoDB") from exc


def list_analytics_snapshots(
    *,
    skip: int = 0,
    limit: int = 20,
    status: str = "active",
) -> AnalyticsSnapshotListResponse:
    collection = _collection()
    query = {} if status == "all" else {"status": status}
    total = collection.count_documents(query)
    documents = (
        collection.find(query)
        .sort("generated_at", -1)
        .skip(skip)
        .limit(limit)
    )
    return AnalyticsSnapshotListResponse(
        total=total,
        items=[_snapshot_to_response(document) for document in documents],
    )


def refresh_analytics_snapshot(
    db: Session,
    snapshot_id: str,
) -> AnalyticsSnapshotResponse:
    if not ObjectId.is_valid(snapshot_id):
        raise AnalyticsNotFoundError("Invalid analytics snapshot ID")

    collection = _collection()
    object_id = ObjectId(snapshot_id)
    existing = collection.find_one({"_id": object_id})
    if existing is None:
        raise AnalyticsNotFoundError("Analytics snapshot was not found")
    if existing.get("status") != "active":
        raise AnalyticsBusinessError("Archived snapshots cannot be refreshed")

    period = existing["period"]
    from_value = period["from"].date() if isinstance(period["from"], datetime) else period["from"]
    to_value = period["to"].date() if isinstance(period["to"], datetime) else period["to"]
    request = AnalyticsSyncRequest(
        from_date=from_value,
        to=to_value,
        date_basis=period["date_basis"],
    )

    refreshed = _build_snapshot(db, request)
    refreshed["generated_at"] = existing["generated_at"]
    refreshed["refreshed_at"] = datetime.now(timezone.utc)
    refreshed["status"] = "active"

    try:
        collection.update_one({"_id": object_id}, {"$set": refreshed})
        updated = collection.find_one({"_id": object_id})
        return _snapshot_to_response(updated)
    except PyMongoError as exc:
        raise AnalyticsBusinessError("Could not refresh analytics snapshot") from exc


def archive_analytics_snapshot(snapshot_id: str) -> AnalyticsSnapshotResponse:
    if not ObjectId.is_valid(snapshot_id):
        raise AnalyticsNotFoundError("Invalid analytics snapshot ID")

    collection = _collection()
    object_id = ObjectId(snapshot_id)
    existing = collection.find_one({"_id": object_id})
    if existing is None:
        raise AnalyticsNotFoundError("Analytics snapshot was not found")
    if existing.get("status") == "archived":
        raise AnalyticsBusinessError("Analytics snapshot is already archived")

    now = datetime.now(timezone.utc)
    try:
        collection.update_one(
            {"_id": object_id},
            {"$set": {"status": "archived", "archived_at": now}},
        )
        updated = collection.find_one({"_id": object_id})
        return _snapshot_to_response(updated)
    except PyMongoError as exc:
        raise AnalyticsBusinessError("Could not archive analytics snapshot") from exc
