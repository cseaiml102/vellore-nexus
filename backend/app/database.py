import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator
from . import config


def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    path = db_path or config.DB_PATH
    conn = sqlite3.connect(path, timeout=10.0, check_same_thread=False, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    return conn


@contextmanager
def db_session(db_path: str | None = None) -> Iterator[sqlite3.Connection]:
    conn = get_connection(db_path)
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def atomic_write(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """
    Executes a concurrency-safe write transaction using BEGIN IMMEDIATE.
    Prevents lost updates / over-recruitment when multiple requests attempt
    to accept applicants for the last remaining vacancy simultaneously.
    (In PostgreSQL 16 production, maps to SELECT ... FOR UPDATE on project_roles.)
    """
    conn.execute("BEGIN IMMEDIATE;")
    try:
        yield conn
        conn.execute("COMMIT;")
    except Exception:
        conn.execute("ROLLBACK;")
        raise


def run_migrations(db_path: str | None = None) -> None:
    sql_file = Path(config.MIGRATIONS_DIR) / "001_initial_schema.sql"
    schema_sql = sql_file.read_text(encoding="utf-8")
    with db_session(db_path) as conn:
        conn.executescript(schema_sql)
        # Default platform settings
        defaults = [
            ("alumni_enabled", "true"),
            ("maintenance_mode", "false"),
            ("ai_matching_enabled", "true"),
            ("max_active_applications_per_student", "15"),
            ("provisional_banner_text", "Provisional Campus Pilot Concept for VIT Vellore — Pending Institutional Approval"),
        ]
        for k, v in defaults:
            conn.execute(
                "INSERT OR IGNORE INTO platform_settings (key, value) VALUES (?, ?)",
                (k, v),
            )
