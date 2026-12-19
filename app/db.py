"""Database access.

Production (Vercel): Postgres, selected by the DATABASE_URL / POSTGRES_URL env var.
Local dev and tests: SQLite file (DB_PATH), used when no Postgres URL is set.

All SQL in the app is written once with `?` placeholders; the Database wrapper
rewrites them to `%s` for Postgres.
"""
import os
import sqlite3
from typing import Any, Iterator, Sequence

from . import config

_SQLITE_SCHEMA = [
    """CREATE TABLE IF NOT EXISTS cart_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id TEXT NOT NULL, product_id TEXT NOT NULL,
        size TEXT NOT NULL, color TEXT NOT NULL, quantity INTEGER NOT NULL,
        UNIQUE (client_id, product_id, size, color))""",
    """CREATE TABLE IF NOT EXISTS wishlist (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id TEXT NOT NULL, product_id TEXT NOT NULL,
        UNIQUE (client_id, product_id))""",
]
_PG_SCHEMA = [
    """CREATE TABLE IF NOT EXISTS cart_items (
        id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        client_id TEXT NOT NULL, product_id TEXT NOT NULL,
        size TEXT NOT NULL, color TEXT NOT NULL, quantity INTEGER NOT NULL,
        UNIQUE (client_id, product_id, size, color))""",
    """CREATE TABLE IF NOT EXISTS wishlist (
        id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        client_id TEXT NOT NULL, product_id TEXT NOT NULL,
        UNIQUE (client_id, product_id))""",
]
_COMMON_SCHEMA = [
    """CREATE TABLE IF NOT EXISTS cart_meta (
        client_id TEXT PRIMARY KEY, promo_code TEXT)""",
    """CREATE TABLE IF NOT EXISTS orders (
        id TEXT PRIMARY KEY, client_id TEXT NOT NULL, status TEXT NOT NULL,
        subtotal INTEGER NOT NULL, discount INTEGER NOT NULL,
        shipping INTEGER NOT NULL, total INTEGER NOT NULL,
        promo_code TEXT, payment_method TEXT NOT NULL,
        customer TEXT NOT NULL, items TEXT NOT NULL, created_at TEXT NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS idx_orders_client ON orders (client_id, created_at)",
    """CREATE TABLE IF NOT EXISTS newsletter (
        email TEXT PRIMARY KEY, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""",
]

_schema_ready = False


class Database:
    """Thin wrapper so routers/services are identical for SQLite and Postgres."""

    def __init__(self, conn: Any, postgres: bool) -> None:
        self.conn = conn
        self.postgres = postgres

    def execute(self, sql: str, params: Sequence[Any] = ()) -> Any:
        if self.postgres:
            sql = sql.replace("?", "%s")
        return self.conn.execute(sql, tuple(params))

    def commit(self) -> None:
        self.conn.commit()

    def rollback(self) -> None:
        self.conn.rollback()

    def close(self) -> None:
        self.conn.close()


def _connect() -> Database:
    if config.DATABASE_URL:
        import psycopg
        from psycopg.rows import dict_row

        # prepare_threshold=None: required behind Neon's pgbouncer (transaction pooling)
        conn = psycopg.connect(config.DATABASE_URL, row_factory=dict_row, prepare_threshold=None)
        return Database(conn, postgres=True)
    if os.getenv("VERCEL"):
        raise RuntimeError(
            "DATABASE_URL is not set. Add a Neon Postgres database to the Vercel project "
            "(Storage tab) or set DATABASE_URL in Environment Variables."
        )
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    # FastAPI may enter/exit a dependency on different worker threads.
    conn = sqlite3.connect(str(config.DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return Database(conn, postgres=False)


def _ensure_schema(db: Database) -> None:
    global _schema_ready
    if _schema_ready:
        return
    statements = (_PG_SCHEMA if db.postgres else _SQLITE_SCHEMA) + _COMMON_SCHEMA
    for stmt in statements:
        db.execute(stmt)
    db.commit()
    _schema_ready = True


def init_db() -> None:
    db = _connect()
    try:
        _ensure_schema(db)
    finally:
        db.close()


def get_db() -> Iterator[Database]:
    db = _connect()
    try:
        # Serverless: lifespan hooks are not guaranteed, so create tables lazily.
        _ensure_schema(db)
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
