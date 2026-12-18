"""Diagnostic endpoints. These do not count as business CRUD endpoints."""

import logging

from fastapi import APIRouter, HTTPException
from pymongo.errors import PyMongoError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db.mongodb import mongo_client
from app.db.mysql import mysql_engine

router = APIRouter(prefix="/health", tags=["Health Check"])
logger = logging.getLogger(__name__)


@router.get("/mysql", summary="Check MySQL connection")
def check_mysql():
    try:
        with mysql_engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {
            "status": "ok",
            "database": "mysql",
            "message": "MySQL connection successful",
        }
    except SQLAlchemyError as exc:
        logger.exception("MySQL health check failed")
        raise HTTPException(
            status_code=503,
            detail={
                "status": "error",
                "database": "mysql",
                "message": "MySQL connection failed. Check service and .env settings.",
            },
        ) from exc


@router.get("/mongodb", summary="Check MongoDB connection")
def check_mongodb():
    try:
        mongo_client.admin.command("ping")
        return {
            "status": "ok",
            "database": "mongodb",
            "message": "MongoDB connection successful",
        }
    except PyMongoError as exc:
        logger.exception("MongoDB health check failed")
        raise HTTPException(
            status_code=503,
            detail={
                "status": "error",
                "database": "mongodb",
                "message": "MongoDB connection failed. Check service and .env settings.",
            },
        ) from exc
