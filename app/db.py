"""Database connection and utilities."""
import hashlib
import psycopg
from contextlib import contextmanager
from pathlib import Path
from typing import Optional, Iterator
from app.settings import settings


def hash_ip(ip: str) -> str:
    """Hash an IP address using SHA-256 with salt for privacy."""
    salted = settings.ip_hash_salt + ip
    return hashlib.sha256(salted.encode()).hexdigest()


@contextmanager
def get_db_connection() -> Iterator[psycopg.Connection]:
    """Get a database connection context manager."""
    conn = psycopg.connect(settings.database_url)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Initialize the database by running the SQL schema."""
    # Load models.sql using absolute path relative to project root
    schema_path = Path(__file__).resolve().parents[1] / "models.sql"
    with open(schema_path, "r", encoding="utf-8") as f:
        schema_sql = f.read()
    
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(schema_sql)

