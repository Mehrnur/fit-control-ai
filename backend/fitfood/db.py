from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from .config import ROOT, settings


def connect(url: str | None = None) -> psycopg.Connection:
    return psycopg.connect(url or settings.database_url, row_factory=dict_row)


@contextmanager
def transaction(url: str | None = None):
    conn = connect(url)
    try:
        with conn.transaction():
            yield conn
    finally:
        conn.close()


def migrate(conn: psycopg.Connection) -> list[str]:
    """Apply db/migrations/*.sql in order, once each."""
    applied: list[str] = []
    with conn.cursor() as cur:
        cur.execute("SELECT to_regclass('schema_migrations') AS t")
        has = cur.fetchone()["t"] is not None
        done = set()
        if has:
            cur.execute("SELECT version FROM schema_migrations")
            done = {r["version"] for r in cur.fetchall()}
    for f in sorted((ROOT / "db" / "migrations").glob("*.sql")):
        if f.stem in done:
            continue
        conn.execute(f.read_text(encoding="utf-8"))
        if f.stem != "001_init":
            conn.execute("INSERT INTO schema_migrations(version) VALUES (%s) ON CONFLICT DO NOTHING", (f.stem,))
        conn.commit()
        applied.append(f.stem)
    return applied
