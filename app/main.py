"""Application entry point for the simplified Chéri(e) API."""

from fastapi import FastAPI

# Import models before the application starts so SQLAlchemy registers
# all four tables and can resolve their relationships.
import app.models  # noqa: F401

from app.api.v1 import analytics, health, products

app = FastAPI(
    title="Chéri(e) Database System API",
    description=(
        "Simplified REST API: MySQL stores operational product data, "
        "while MongoDB stores analytical snapshots aggregated from MySQL orders."
    ),
    version="3.0.0",
)

# Health checks are diagnostic routes and do not count toward the
# required eight business CRUD endpoints.
app.include_router(health.router, prefix="/api/v1")
app.include_router(products.router, prefix="/api/v1")
app.include_router(analytics.router, prefix="/api/v1")


@app.get("/", tags=["Root"])
def read_root():
    return {
        "message": "Welcome to Chéri(e) Database System API",
        "version": app.version,
        "docs": "/docs",
    }
