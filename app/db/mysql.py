
"""MySQL database setup using SQLAlchemy and PyMySQL."""

from sqlalchemy import URL, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import (
    MYSQL_DATABASE,
    MYSQL_HOST,
    MYSQL_PASSWORD,
    MYSQL_PORT,
    MYSQL_USER,
)


# 1. MySQL connection URL
mysql_url = URL.create(
    drivername="mysql+pymysql",
    username=MYSQL_USER,
    password=MYSQL_PASSWORD,
    host=MYSQL_HOST,
    port=MYSQL_PORT,
    database=MYSQL_DATABASE,
    query={"charset": "utf8mb4"},
)


# 2. Database engine
mysql_engine = create_engine(
    mysql_url,
    pool_pre_ping=True,
    pool_recycle=1800,
)


# 3. Base class for all SQLAlchemy models
class Base(DeclarativeBase):
    pass


# 4. Database session factory
SessionLocal = sessionmaker(
    bind=mysql_engine,
    autocommit=False,
    autoflush=False,
)


# 5. Database session dependency
def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
