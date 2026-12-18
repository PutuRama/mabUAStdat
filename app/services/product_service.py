"""Business logic for the simplified Chéri(e) product API."""

from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.product import Category, Product
from app.schemas.product import ProductCreate, ProductUpdate


class ProductNotFoundError(LookupError):
    """Raised when a product does not exist."""


class ProductBusinessError(ValueError):
    """Raised when a product operation violates a business rule."""


def create_product(db: Session, data: ProductCreate) -> Product:
    category = db.get(Category, data.category_id)
    if category is None:
        raise ProductNotFoundError(
            f"Category with ID {data.category_id} was not found"
        )

    existing = (
        db.query(Product)
        .filter(Product.product_code == data.product_code)
        .first()
    )
    if existing:
        raise ProductBusinessError("Product code already exists")

    product = Product(**data.model_dump())
    try:
        db.add(product)
        db.commit()
        db.refresh(product)
        return product
    except IntegrityError as exc:
        db.rollback()
        raise ProductBusinessError(
            "Product could not be created; check category and unique product code"
        ) from exc


def get_product(db: Session, product_id: int) -> Product:
    product = (
        db.query(Product)
        .options(joinedload(Product.category))
        .filter(Product.product_id == product_id)
        .first()
    )
    if product is None:
        raise ProductNotFoundError(f"Product with ID {product_id} was not found")
    return product


def get_products(
    db: Session,
    *,
    skip: int = 0,
    limit: int = 20,
    category_id: int | None = None,
    occasion: str | None = None,
    search: str | None = None,
    active_only: bool = True,
) -> dict:
    query = db.query(Product).options(joinedload(Product.category))

    if active_only:
        query = query.filter(Product.is_active.is_(True))
    if category_id is not None:
        query = query.filter(Product.category_id == category_id)
    if occasion:
        query = query.filter(Product.occasion.ilike(f"%{occasion}%"))
    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(Product.name.ilike(pattern), Product.product_code.ilike(pattern))
        )

    total = query.order_by(None).count()
    items = (
        query.order_by(Product.product_id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return {"total": total, "items": items}


def update_product(db: Session, product_id: int, data: ProductUpdate) -> Product:
    product = get_product(db, product_id)
    changes = data.model_dump(exclude_unset=True)
    if not changes:
        raise ProductBusinessError("No product fields were provided for update")

    if "category_id" in changes:
        category = db.get(Category, changes["category_id"])
        if category is None:
            raise ProductNotFoundError(
                f"Category with ID {changes['category_id']} was not found"
            )

    new_code = changes.get("product_code")
    if new_code and new_code != product.product_code:
        duplicate = (
            db.query(Product)
            .filter(
                Product.product_code == new_code,
                Product.product_id != product_id,
            )
            .first()
        )
        if duplicate:
            raise ProductBusinessError("Product code already exists")

    for field, value in changes.items():
        setattr(product, field, value)

    try:
        db.commit()
        db.refresh(product)
        return product
    except IntegrityError as exc:
        db.rollback()
        raise ProductBusinessError("Product could not be updated") from exc


def deactivate_product(db: Session, product_id: int) -> Product:
    product = get_product(db, product_id)
    if not product.is_active:
        raise ProductBusinessError("Product is already inactive")

    product.is_active = False
    try:
        db.commit()
        db.refresh(product)
        return product
    except IntegrityError as exc:
        db.rollback()
        raise ProductBusinessError("Product could not be deactivated") from exc
