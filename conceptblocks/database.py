from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy import event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from conceptblocks.config import ROOT, get_settings


class Base(DeclarativeBase):
    pass


def build_engine():
    url = make_url(get_settings().database_url)
    connect_args = {}
    if url.drivername.startswith("sqlite"):
        if url.database and url.database != ":memory:" and not Path(url.database).is_absolute():
            path = (ROOT / url.database).resolve()
            path.parent.mkdir(parents=True, exist_ok=True)
            url = url.set(database=str(path))
        connect_args["check_same_thread"] = False
    db_engine = create_engine(url, pool_pre_ping=True, connect_args=connect_args)
    if url.drivername.startswith("sqlite"):
        @event.listens_for(db_engine, "connect")
        def enable_sqlite_foreign_keys(connection, _record):
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=5000")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.close()

    return db_engine


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session
