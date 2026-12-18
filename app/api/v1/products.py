"""MySQL product CRUD endpoints for the simplified Chéri(e) API."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.mysql import get_db
from app.schemas.product import (
    ProductCreate,
    ProductListResponse,
    ProductResponse,
    ProductUpdate,
)
from app.services.product_service import (
    ProductBusinessError,
    ProductNotFoundError,
    create_product,
    deactivate_product,
    get_products,
    update_product,
)

router = APIRouter(
    prefix="/products",
    tags=["Products (MySQL)"],
)


@router.post(
    "",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a product",
    description="Create a product record in the MySQL operational database.",
)
def create_product_endpoint(
    payload: ProductCreate,
    db: Session = Depends(get_db),
):
    """Create one product after validating its category and unique code."""
    try:
        return create_product(db, payload)
    except ProductNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ProductBusinessError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MySQL is temporarily unavailable. Please try again.",
        ) from exc


@router.get(
    "",
    response_model=ProductListResponse,
    summary="List products",
    description="Read active products from MySQL with optional filters and pagination.",
)
def read_products_endpoint(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    category_id: int | None = Query(default=None, gt=0),
    occasion: str | None = Query(default=None, min_length=1, max_length=80),
    search: str | None = Query(default=None, min_length=1, max_length=150),
    active_only: bool = Query(default=True),
    db: Session = Depends(get_db),
):
    """Return a paginated product list."""
    try:
        return get_products(
            db,
            skip=skip,
            limit=limit,
            category_id=category_id,
            occasion=occasion,
            search=search,
            active_only=active_only,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not read products from MySQL. Please try again.",
        ) from exc


@router.put(
    "/{product_id}",
    response_model=ProductResponse,
    summary="Update a product",
    description="Update the supplied fields of an existing MySQL product.",
)
def update_product_endpoint(
    product_id: int,
    payload: ProductUpdate,
    db: Session = Depends(get_db),
):
    """Update product information."""
    if product_id <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="product_id must be greater than zero",
        )

    try:
        return update_product(db, product_id, payload)
    except ProductNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ProductBusinessError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MySQL is temporarily unavailable. Please try again.",
        ) from exc


@router.delete(
    "/{product_id}",
    response_model=ProductResponse,
    summary="Deactivate a product",
    description=(
        "Soft-delete a product by setting is_active to false. "
        "The product row is preserved for order history."
    ),
)
def deactivate_product_endpoint(
    product_id: int,
    db: Session = Depends(get_db),
):
    """Deactivate rather than physically delete a product."""
    if product_id <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="product_id must be greater than zero",
        )

    try:
        return deactivate_product(db, product_id)
    except ProductNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ProductBusinessError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MySQL is temporarily unavailable. Please try again.",
        ) from exc
