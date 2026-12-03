"""SQLite persistence: orders, stock, slot bookings and owner alerts survive restarts.

The data structures (heap, hash map, slots) stay in memory and do the real work.
This file only saves their state and loads it again on startup.
"""

import sqlite3
import threading
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS stock (product_id INTEGER PRIMARY KEY, stock INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY, customer TEXT, description TEXT,
    total REAL, date TEXT, start_hour INTEGER);
CREATE TABLE IF NOT EXISTS bookings (
    date TEXT, start_hour INTEGER, count INTEGER NOT NULL, PRIMARY KEY (date, start_hour));
CREATE TABLE IF NOT EXISTS alerts (id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL);
"""


class Storage:
    def __init__(self, path: str = ":memory:"):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        # Gradio and the Gemini worker threads all call the tools, so share the
        # connection across threads and guard it with a lock.
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock:
            self._conn.executescript(SCHEMA)

    def _read(self, sql: str) -> list:
        with self._lock:
            return self._conn.execute(sql).fetchall()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # --- load (on startup) ---------------------------------------------------

    def load_stock(self) -> dict:
        return dict(self._read("SELECT product_id, stock FROM stock"))

    def load_orders(self) -> list:
        return self._read(
            "SELECT id, customer, description, total, date, start_hour FROM orders ORDER BY id")

    def load_bookings(self) -> dict:
        return {(d, h): c for d, h, c in self._read("SELECT date, start_hour, count FROM bookings")}

    def load_alerts(self) -> list:
        return [row[0] for row in self._read("SELECT text FROM alerts ORDER BY id")]

    # --- save ------------------------------------------------------------------

    def save_stock(self, product_id: int, stock: int) -> None:
        with self._lock, self._conn:
            self._conn.execute("INSERT OR REPLACE INTO stock VALUES (?, ?)", (product_id, stock))

    def add_alert(self, text: str) -> None:
        with self._lock, self._conn:
            self._conn.execute("INSERT INTO alerts (text) VALUES (?)", (text,))

    def record_order(self, order, stock_updates: dict, booking: tuple) -> None:
        """Save a new order, the new stock levels and the slot count in ONE transaction,
        so a crash can never leave stock reduced without the order (or the reverse)."""
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?)",
                (order.id, order.customer, order.description, order.total,
                 order.date, order.start_hour))
            for product_id, stock in stock_updates.items():
                self._conn.execute("INSERT OR REPLACE INTO stock VALUES (?, ?)", (product_id, stock))
            self._conn.execute("INSERT OR REPLACE INTO bookings VALUES (?, ?, ?)", booking)
