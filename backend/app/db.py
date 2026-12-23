"""Database connection: the SQLAlchemy engine, the session factory and get_db.

One engine (a pool of Postgres connections) is shared by the whole process.
Each API request borrows one session from it through the get_db dependency.
"""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    """Parent class of every table in models.py; Base.metadata knows all tables."""


# pool_pre_ping checks a pooled connection is still alive before handing it out.
engine = create_engine(get_settings().database_url, pool_pre_ping=True)
# expire_on_commit=False: objects stay readable after commit (no surprise reloads).
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: open a session for one request and always close it after."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
