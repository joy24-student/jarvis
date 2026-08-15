"""
JARVIS v12 - Room & Spatial Database Engine
============================================
SQLite + FTS5 Full-Text Search database for tracking physical rooms, items,
devices, sensors, and spatial memories. Provides natural language room inspection by AI.

Database Path: config/jarvis_room_database.db

Usage:
    room_db.add_room("Office", floor=1, description="Primary workstation room")
    room_db.add_item("Office", "Dual Monitors", category="electronics", location="Main Desk")
    room_db.update_sensor("Office", "temperature", "24C")
    room_db.search_spatial("where is my laptop?")
    room_db.inspect_room_for_ai("Office")
"""
from __future__ import annotations
import json
import sqlite3
import time
from pathlib import Path
from typing import Any, List, Optional, Tuple

from automation_platform.core.logger import log

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DB_PATH  = BASE_DIR / "config" / "jarvis_room_database.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)


class RoomDatabaseEngine:
    """
    Room & Spatial Memory Database.
    Allows JARVIS to track physical rooms, items, devices, and state.
    """

    def __init__(self):
        self._log = log.get("room_db")
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        """Create tables and FTS5 full-text search index if not exist."""
        with self._get_conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS rooms (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    floor INTEGER DEFAULT 1,
                    description TEXT,
                    created_at REAL
                );

                CREATE TABLE IF NOT EXISTS room_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    room_name TEXT NOT NULL,
                    item_name TEXT NOT NULL,
                    category TEXT DEFAULT 'general',
                    location_detail TEXT,
                    status TEXT DEFAULT 'present',
                    updated_at REAL,
                    FOREIGN KEY(room_name) REFERENCES rooms(name)
                );

                CREATE TABLE IF NOT EXISTS room_sensors (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    room_name TEXT NOT NULL,
                    sensor_name TEXT NOT NULL,
                    value TEXT NOT NULL,
                    updated_at REAL,
                    FOREIGN KEY(room_name) REFERENCES rooms(name)
                );

                -- FTS5 Full-Text Search Table
                CREATE VIRTUAL TABLE IF NOT EXISTS room_fts USING fts5(
                    room_name,
                    item_name,
                    category,
                    location_detail,
                    status
                );
            """)
        self._log.info(f"Room Database initialized at {DB_PATH}")

    # ── Room Operations ────────────────────────────────────────────────────────
    def add_room(self, name: str, floor: int = 1, description: str = "") -> bool:
        """Add or update a room record."""
        try:
            with self._get_conn() as conn:
                conn.execute(
                    "INSERT INTO rooms (name, floor, description, created_at) VALUES (?, ?, ?, ?) "
                    "ON CONFLICT(name) DO UPDATE SET floor=excluded.floor, description=excluded.description",
                    (name.strip(), floor, description, time.time())
                )
            self._log.info(f"Room '{name}' registered.")
            return True
        except Exception as e:
            self._log.error(f"Failed to add room: {e}")
            return False

    def list_rooms(self) -> List[dict]:
        with self._get_conn() as conn:
            rows = conn.execute("SELECT * FROM rooms ORDER BY name").fetchall()
        return [dict(r) for r in rows]

    # ── Item & Spatial Operations ──────────────────────────────────────────────
    def add_item(self, room_name: str, item_name: str, category: str = "general", location_detail: str = "", status: str = "present") -> bool:
        """Add an item into a room and index for FTS search."""
        self.add_room(room_name)  # ensure room exists
        try:
            with self._get_conn() as conn:
                cur = conn.execute(
                    "INSERT INTO room_items (room_name, item_name, category, location_detail, status, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (room_name, item_name, category, location_detail, status, time.time())
                )
                conn.execute(
                    "INSERT INTO room_fts (room_name, item_name, category, location_detail, status) VALUES (?, ?, ?, ?, ?)",
                    (room_name, item_name, category, location_detail, status)
                )
            self._log.info(f"Added item '{item_name}' to room '{room_name}'")
            return True
        except Exception as e:
            self._log.error(f"Failed to add item: {e}")
            return False

    def update_sensor(self, room_name: str, sensor_name: str, value: str) -> bool:
        """Update a room sensor/device status (e.g. temperature, lights)."""
        self.add_room(room_name)
        try:
            with self._get_conn() as conn:
                conn.execute(
                    "INSERT INTO room_sensors (room_name, sensor_name, value, updated_at) VALUES (?, ?, ?, ?) "
                    "ON CONFLICT(id) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
                    (room_name, sensor_name, value, time.time())
                )
            self._log.info(f"Sensor '{sensor_name}' in '{room_name}' set to '{value}'")
            return True
        except Exception as e:
            self._log.error(f"Failed to update sensor: {e}")
            return False

    # ── AI Natural Language Room Inspector ──────────────────────────────────────
    def inspect_room_for_ai(self, room_name: str) -> str:
        """Return a formatted Markdown summary of a room for AI context."""
        with self._get_conn() as conn:
            room = conn.execute("SELECT * FROM rooms WHERE name LIKE ?", (f"%{room_name}%",)).fetchone()
            if not room:
                return f"Room '{room_name}' not found in spatial database."

            r_name = room["name"]
            items = conn.execute("SELECT * FROM room_items WHERE room_name=?", (r_name,)).fetchall()
            sensors = conn.execute("SELECT * FROM room_sensors WHERE room_name=?", (r_name,)).fetchall()

        lines = [f"### Room Profile: {r_name} (Floor {room['floor']})", f"**Description:** {room['description'] or 'N/A'}\n"]

        if items:
            lines.append("**Tracked Items:**")
            for it in items:
                lines.append(f"- **{it['item_name']}** ({it['category']}): {it['location_detail'] or 'General area'} [{it['status']}]")
        else:
            lines.append("No tracked items registered for this room.")

        if sensors:
            lines.append("\n**Devices & Sensors:**")
            for s in sensors:
                lines.append(f"- **{s['sensor_name']}**: {s['value']}")

        return "\n".join(lines)

    def search_spatial(self, query: str) -> List[dict]:
        """Search items & rooms via SQLite FTS5."""
        q_clean = query.replace("'", "''").strip()
        results = []
        try:
            with self._get_conn() as conn:
                rows = conn.execute(
                    "SELECT * FROM room_fts WHERE room_fts MATCH ? LIMIT 20", (f"*{q_clean}*",)
                ).fetchall()
                results = [dict(r) for r in rows]
        except Exception:
            # Fallback simple LIKE search
            with self._get_conn() as conn:
                rows = conn.execute(
                    "SELECT * FROM room_items WHERE item_name LIKE ? OR room_name LIKE ? OR location_detail LIKE ?",
                    (f"%{q_clean}%", f"%{q_clean}%", f"%{q_clean}%")
                ).fetchall()
                results = [dict(r) for r in rows]

        return results


# Singleton
room_db = RoomDatabaseEngine()
