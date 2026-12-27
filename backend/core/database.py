"""
Database connection and session management.

Provides SQLAlchemy engine and session factory with connection pooling.
"""

from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import QueuePool

from core.config import get_settings


def get_engine() -> Engine:
    """
    Create SQLAlchemy engine with connection pooling.

    Returns
    -------
    Engine
        SQLAlchemy engine instance
    """
    settings = get_settings()
    return create_engine(
        settings.database_url,
        poolclass=QueuePool,
        # All are kept: a new one reads PostGIS from the disk (map_tiles._load_postgis),
        # so one opened above the pool's size for each burst made the burst wait
        pool_size=15,
        max_overflow=0,
        pool_timeout=30,
        pool_recycle=86400,
        echo=settings.log_level == "DEBUG",
        connect_args={
            "options": f"-c statement_timeout={settings.db_statement_timeout_ms}",
        },
    )


# Global engine instance (lazy initialization)
_engine: Engine | None = None


def get_db_engine() -> Engine:
    """
    Get or create the database engine.

    Returns
    -------
    Engine
        SQLAlchemy engine instance
    """
    global _engine
    if _engine is None:
        _engine = get_engine()
        SessionLocal.configure(bind=_engine)
    return _engine


# Session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False)


def get_db() -> Generator[Session, None, None]:
    """
    Dependency for FastAPI to get database session.

    Yields
    ------
    Session
        SQLAlchemy session

    Examples
    --------
    >>> @app.get("/items")
    ... def get_items(db: Session = Depends(get_db)):
    ...     return db.query(Item).all()
    """
    get_db_engine()  # ensure engine + SessionLocal configured
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def get_db_session() -> Generator[Session, None, None]:
    """
    Context manager for database session.

    For use in scripts and non-FastAPI contexts.

    Yields
    ------
    Session
        SQLAlchemy session

    Examples
    --------
    >>> with get_db_session() as db:
    ...     db.execute(text("SELECT 1"))
    """
    get_db_engine()  # ensure engine + SessionLocal configured
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
