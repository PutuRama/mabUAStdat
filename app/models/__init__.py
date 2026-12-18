"""Register the four simplified MySQL models."""

from app.models.product import Category, Product
from app.models.order import Order, OrderItem

__all__ = ["Category", "Product", "Order", "OrderItem"]
