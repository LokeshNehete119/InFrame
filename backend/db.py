from contextlib import contextmanager
from pathlib import Path
import psycopg
from psycopg.rows import dict_row
from .config import DSN


def connect():
    return psycopg.connect(DSN, row_factory=dict_row, connect_timeout=5, autocommit=True)


@contextmanager
def video_lock(conn, key):
    """Serialize filesystem mutation across worker and API connections."""
    args = (str(key),)
    conn.execute("SELECT pg_advisory_lock(738414, hashtext(%s))", args)
    try:
        yield
    finally:
        conn.execute("SELECT pg_advisory_unlock(738414, hashtext(%s))", args)


def initialize():
    with connect() as conn, conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(738413,hashtext(current_schema()::text))")
        conn.execute(Path(__file__).with_name("schema.sql").read_text())
        conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version text PRIMARY KEY)")
        for file in sorted(Path(__file__).with_name("migrations").glob("*.sql")):
            if not conn.execute("SELECT 1 FROM schema_migrations WHERE version=%s", (file.stem,)).fetchone():
                conn.execute(file.read_text())
                conn.execute("INSERT INTO schema_migrations VALUES (%s)", (file.stem,))
