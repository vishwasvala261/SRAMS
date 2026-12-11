"""Database engine/session management (SQLAlchemy 2.x)."""

import os
import sys
from contextlib import contextmanager
from typing import Dict, Iterator, Optional

if sys.platform == "win32":
    os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT_RUNTIME", "1")

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


class Database:
    """Owns the engine and hands out sessions. One instance per Flask app."""

    def __init__(self, database_url, connect_args: Optional[Dict[str, object]] = None):
        self.engine: Optional[Engine] = None
        self._session_factory: Optional[sessionmaker] = None
        if database_url is not None:
            self.configure(database_url, connect_args=connect_args)

    @property
    def is_configured(self) -> bool:
        return self.engine is not None

    def configure(
        self, database_url, connect_args: Optional[Dict[str, object]] = None
    ) -> None:
        url_text = str(database_url)
        kwargs = {"pool_pre_ping": True, "future": True}
        if url_text.startswith("sqlite"):
            kwargs["connect_args"] = {"timeout": 30, "check_same_thread": False}
        else:
            kwargs.update(pool_recycle=1800, pool_size=10, max_overflow=10)
            if connect_args:
                kwargs["connect_args"] = dict(connect_args)
        self.engine = create_engine(database_url, **kwargs)
        if url_text.startswith("sqlite"):
            @event.listens_for(self.engine, "connect")
            def _set_sqlite_pragma(dbapi_conn, _conn_record):
                cursor = dbapi_conn.cursor()
                cursor.execute("PRAGMA journal_mode=WAL")
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.execute("PRAGMA busy_timeout=30000")
                cursor.close()
        self._session_factory = sessionmaker(
            bind=self.engine, expire_on_commit=False, future=True
        )

    @contextmanager
    def session(self) -> Iterator[Session]:
        if self._session_factory is None:
            raise RuntimeError("Database is not configured")
        session = self._session_factory()
        try:
            yield session
        finally:
            session.close()

    def create_all(self) -> None:
        from .schema_safety import require_schema_bootstrap_enabled

        require_schema_bootstrap_enabled("Database.create_all")
        # Import models so they are registered on Base.metadata.
        from . import models  # noqa: F401

        Base.metadata.create_all(self.engine)
