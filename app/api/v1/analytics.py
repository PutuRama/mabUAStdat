"""MongoDB analytics snapshot CRUD endpoints."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.errors import PyMongoError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.mysql import get_db
from app.schemas.analytics import (
    AnalyticsSnapshotListResponse,
    AnalyticsSnapshotResponse,
    AnalyticsSyncRequest,
)
from app.services.analytics_service import (
    AnalyticsBusinessError,
    AnalyticsNotFoundError,
    archive_analytics_snapshot,
    create_analytics_snapshot,
    list_analytics_snapshots,
    refresh_analytics_snapshot,
)

router = APIRouter(
    prefix="/analytics",
    tags=["Analytics Snapshots (MongoDB)"],
)


@router.post(
    "/snapshots",
    response_model=AnalyticsSnapshotResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an analytics snapshot",
    description=(
        "Aggregate order and order-item data from MySQL, then store "
        "the resulting analytics snapshot in MongoDB."
    ),
)
def create_snapshot_endpoint(
    payload: AnalyticsSyncRequest,
    db: Session = Depends(get_db),
):
    """Create a new snapshot document in MongoDB."""
    try:
        return create_analytics_snapshot(db, payload)
    except AnalyticsBusinessError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except (SQLAlchemyError, PyMongoError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not generate or save analytics. Check both databases.",
        ) from exc


@router.get(
    "/snapshots",
    response_model=AnalyticsSnapshotListResponse,
    summary="List analytics snapshots",
    description="Read saved analytics snapshot documents from MongoDB.",
)
def read_snapshots_endpoint(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    snapshot_status: Literal["active", "archived", "all"] = Query(
        default="active",
        alias="status",
    ),
):
    """Return saved snapshots with pagination and optional status filtering."""
    try:
        return list_analytics_snapshots(
            skip=skip,
            limit=limit,
            status=snapshot_status,
        )
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not read analytics snapshots from MongoDB.",
        ) from exc


@router.put(
    "/snapshots/{snapshot_id}",
    response_model=AnalyticsSnapshotResponse,
    summary="Refresh an analytics snapshot",
    description=(
        "Recalculate analytics from the current MySQL source data and update "
        "the existing MongoDB document without changing its snapshot ID."
    ),
)
def refresh_snapshot_endpoint(
    snapshot_id: str,
    db: Session = Depends(get_db),
):
    """Refresh an existing active snapshot."""
    try:
        return refresh_analytics_snapshot(db, snapshot_id)
    except AnalyticsNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except AnalyticsBusinessError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except (SQLAlchemyError, PyMongoError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not refresh analytics. Check both databases.",
        ) from exc


@router.delete(
    "/snapshots/{snapshot_id}",
    response_model=AnalyticsSnapshotResponse,
    summary="Archive an analytics snapshot",
    description=(
        "Soft-delete a snapshot by changing its status to archived. "
        "The MongoDB document is preserved."
    ),
)
def archive_snapshot_endpoint(snapshot_id: str):
    """Archive an existing analytics snapshot instead of deleting it."""
    try:
        return archive_analytics_snapshot(snapshot_id)
    except AnalyticsNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except AnalyticsBusinessError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not archive analytics snapshot in MongoDB.",
        ) from exc
