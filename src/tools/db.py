import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[2] / "data" / "business.db"


def connect_ro() -> sqlite3.Connection:
    """Read-only: tool tidak bisa mengubah data (eksekusi aman)."""
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn
