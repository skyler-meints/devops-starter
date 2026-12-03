"""Items, stored in a Postgres table."""

import psycopg
from psycopg.rows import dict_row

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id         SERIAL PRIMARY KEY,
    name       TEXT NOT NULL,
    quantity   INTEGER NOT NULL CHECK (quantity >= 0),
    photo_key  TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""


class ItemStore:
    """Reads and writes the `items` table. Creates the table the first time it's used."""

    def __init__(self, database_url: str):
        self.database_url = database_url
        self._ready = False

    def _connect(self):
        conn = psycopg.connect(self.database_url, connect_timeout=3, row_factory=dict_row)
        if not self._ready:
            with conn.cursor() as cur:
                cur.execute(SCHEMA)
            conn.commit()
            self._ready = True
        return conn

    def ping(self) -> None:
        """Raise if the database can't be reached."""
        with self._connect() as conn:
            conn.execute("SELECT 1")

    def list(self) -> list[dict]:
        with self._connect() as conn:
            return conn.execute(
                "SELECT id, name, quantity, photo_key FROM items ORDER BY id"
            ).fetchall()

    def get(self, item_id: int) -> dict | None:
        with self._connect() as conn:
            return conn.execute(
                "SELECT id, name, quantity, photo_key FROM items WHERE id = %s", (item_id,)
            ).fetchone()

    def create(self, name: str, quantity: int) -> dict:
        with self._connect() as conn:
            return conn.execute(
                "INSERT INTO items (name, quantity) VALUES (%s, %s) "
                "RETURNING id, name, quantity, photo_key",
                (name, quantity),
            ).fetchone()

    def set_photo(self, item_id: int, key: str) -> None:
        with self._connect() as conn:
            conn.execute("UPDATE items SET photo_key = %s WHERE id = %s", (key, item_id))
