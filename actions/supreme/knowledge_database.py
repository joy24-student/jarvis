"""
JARVIS Supreme Orchestrator v7 - SQLite Knowledge Database
===========================================================
High-performance local SQLite database storing user preferences, project snippets,
key decisions, conversation summaries, and fast keyword/semantic search.

Usage:
    knowledge_db.save("user_preference", "My favorite font is Inter", tags=["ui", "fonts"])
    knowledge_db.search("font")
    knowledge_db.get_by_category("user_preference")
    knowledge_db.delete(item_id)
    knowledge_db.export_all()
"""
from __future__ import annotations
import json
import sqlite3
import time
import hashlib
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DB_PATH = BASE_DIR / "config" / "jarvis_knowledge.db"


class KnowledgeDatabase:
    """
    Persistent SQLite knowledge store for JARVIS.
    Categories: user_preference, project_snippet, decision, conversation,
                reminder, site_knowledge, ai_training, general
    """

    def __init__(self):
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(DB_PATH), timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _init_db(self):
        """Create tables if they don't exist."""
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS knowledge (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    category    TEXT NOT NULL DEFAULT 'general',
                    key         TEXT,
                    value       TEXT NOT NULL,
                    tags        TEXT DEFAULT '[]',
                    source      TEXT DEFAULT 'user',
                    confidence  REAL DEFAULT 1.0,
                    access_count INTEGER DEFAULT 0,
                    created_at  REAL NOT NULL,
                    updated_at  REAL NOT NULL
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_category ON knowledge(category)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_key ON knowledge(key)
            """)
            conn.execute("""
                CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts
                USING fts5(key, value, tags, content=knowledge, content_rowid=id)
            """)
            conn.execute("""
                CREATE TRIGGER IF NOT EXISTS knowledge_ai AFTER INSERT ON knowledge BEGIN
                    INSERT INTO knowledge_fts(rowid, key, value, tags)
                    VALUES (new.id, COALESCE(new.key,''), new.value, COALESCE(new.tags,''));
                END
            """)
            conn.execute("""
                CREATE TRIGGER IF NOT EXISTS knowledge_au AFTER UPDATE ON knowledge BEGIN
                    INSERT INTO knowledge_fts(knowledge_fts, rowid, key, value, tags)
                    VALUES ('delete', old.id, COALESCE(old.key,''), old.value, COALESCE(old.tags,''));
                    INSERT INTO knowledge_fts(rowid, key, value, tags)
                    VALUES (new.id, COALESCE(new.key,''), new.value, COALESCE(new.tags,''));
                END
            """)
            conn.execute("""
                CREATE TRIGGER IF NOT EXISTS knowledge_ad AFTER DELETE ON knowledge BEGIN
                    INSERT INTO knowledge_fts(knowledge_fts, rowid, key, value, tags)
                    VALUES ('delete', old.id, COALESCE(old.key,''), old.value, COALESCE(old.tags,''));
                END
            """)
            conn.commit()
        print(f"[KnowledgeDB] Initialized: {DB_PATH}")

    def _log(self, msg: str):
        print(f"[KnowledgeDB] {msg}")

    # ── Write Operations ────────────────────────────────────────────────────────
    def save(
        self,
        value: str,
        category: str = "general",
        key: Optional[str] = None,
        tags: list[str] | None = None,
        source: str = "user",
        confidence: float = 1.0,
    ) -> int:
        """
        Save a knowledge item. Returns the new row ID.
        If a matching key already exists in the same category, it updates it.
        """
        now = time.time()
        tags_json = json.dumps(tags or [])

        with self._connect() as conn:
            if key:
                # Upsert by (category, key)
                existing = conn.execute(
                    "SELECT id FROM knowledge WHERE category=? AND key=?",
                    (category, key)
                ).fetchone()
                if existing:
                    conn.execute(
                        "UPDATE knowledge SET value=?, tags=?, updated_at=?, confidence=? WHERE id=?",
                        (value, tags_json, now, confidence, existing["id"])
                    )
                    conn.commit()
                    self._log(f"Updated [{category}] key='{key}' (ID: {existing['id']})")
                    return existing["id"]

            cursor = conn.execute(
                """INSERT INTO knowledge (category, key, value, tags, source, confidence, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (category, key, value, tags_json, source, confidence, now, now)
            )
            conn.commit()
            row_id = cursor.lastrowid
            self._log(f"Saved [{category}] key='{key}' value='{value[:50]}...' (ID: {row_id})")
            return row_id

    def save_preference(self, key: str, value: str) -> int:
        """Convenience: save a user preference."""
        return self.save(value, category="user_preference", key=key, tags=["preference"])

    def save_snippet(self, title: str, code: str, language: str = "python") -> int:
        """Save a code snippet."""
        return self.save(
            code, category="project_snippet",
            key=title, tags=["code", language], source="ai"
        )

    def save_decision(self, topic: str, decision: str, reason: str = "") -> int:
        """Save an important decision with reasoning."""
        value = f"DECISION: {decision}\nREASON: {reason}" if reason else decision
        return self.save(value, category="decision", key=topic, tags=["decision"])

    def save_conversation_summary(self, summary: str, session_id: str = "") -> int:
        """Save a conversation or session summary."""
        key = f"session_{session_id}" if session_id else f"session_{int(time.time())}"
        return self.save(summary, category="conversation", key=key, tags=["chat", "history"])

    # ── Read Operations ─────────────────────────────────────────────────────────
    def get_by_id(self, item_id: int) -> dict | None:
        """Retrieve a knowledge item by ID."""
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM knowledge WHERE id=?", (item_id,)).fetchone()
            if row:
                conn.execute("UPDATE knowledge SET access_count = access_count + 1 WHERE id=?", (item_id,))
                conn.commit()
                return dict(row)
            return None

    def get_by_key(self, key: str, category: str | None = None) -> dict | None:
        """Retrieve a specific knowledge item by key."""
        with self._connect() as conn:
            if category:
                row = conn.execute(
                    "SELECT * FROM knowledge WHERE key=? AND category=?", (key, category)
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT * FROM knowledge WHERE key=? ORDER BY updated_at DESC LIMIT 1", (key,)
                ).fetchone()
            return dict(row) if row else None

    def get_preference(self, key: str) -> str | None:
        """Get a user preference value by key."""
        item = self.get_by_key(key, category="user_preference")
        return item["value"] if item else None

    def get_by_category(self, category: str, limit: int = 50) -> list[dict]:
        """Get all items in a category, newest first."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM knowledge WHERE category=? ORDER BY updated_at DESC LIMIT ?",
                (category, limit)
            ).fetchall()
            return [dict(r) for r in rows]

    def get_all(self, limit: int = 200) -> list[dict]:
        """Get all knowledge items."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM knowledge ORDER BY updated_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    def get_recent(self, n: int = 10) -> list[dict]:
        """Get N most recently added/updated items."""
        return self.get_all(limit=n)

    # ── Search ──────────────────────────────────────────────────────────────────
    def search(self, query: str, limit: int = 20) -> list[dict]:
        """
        Full-text search across all knowledge items.
        Uses SQLite FTS5 for fast full-text matching.
        """
        self._log(f"Searching: '{query}'")
        with self._connect() as conn:
            try:
                rows = conn.execute(
                    """SELECT k.* FROM knowledge k
                       JOIN knowledge_fts fts ON k.id = fts.rowid
                       WHERE knowledge_fts MATCH ?
                       ORDER BY rank LIMIT ?""",
                    (query, limit)
                ).fetchall()
                results = [dict(r) for r in rows]
            except Exception:
                # Fallback LIKE search
                like = f"%{query}%"
                rows = conn.execute(
                    """SELECT * FROM knowledge
                       WHERE value LIKE ? OR key LIKE ? OR tags LIKE ?
                       ORDER BY updated_at DESC LIMIT ?""",
                    (like, like, like, limit)
                ).fetchall()
                results = [dict(r) for r in rows]

            self._log(f"Search returned {len(results)} results")
            return results

    def search_by_tags(self, tags: list[str], limit: int = 20) -> list[dict]:
        """Search items that contain ANY of the given tags."""
        results = []
        seen_ids = set()
        for tag in tags:
            for item in self.search(tag, limit=limit):
                if item["id"] not in seen_ids:
                    results.append(item)
                    seen_ids.add(item["id"])
        return results[:limit]

    # ── Update & Delete ─────────────────────────────────────────────────────────
    def update(self, item_id: int, value: str, tags: list[str] | None = None) -> bool:
        """Update a knowledge item's value and tags."""
        now = time.time()
        with self._connect() as conn:
            params = [value, now]
            sql = "UPDATE knowledge SET value=?, updated_at=?"
            if tags is not None:
                sql += ", tags=?"
                params.append(json.dumps(tags))
            sql += " WHERE id=?"
            params.append(item_id)
            conn.execute(sql, params)
            conn.commit()
        self._log(f"Updated ID {item_id}")
        return True

    def delete(self, item_id: int) -> bool:
        """Delete a knowledge item by ID."""
        with self._connect() as conn:
            conn.execute("DELETE FROM knowledge WHERE id=?", (item_id,))
            conn.commit()
        self._log(f"Deleted ID {item_id}")
        return True

    def delete_by_category(self, category: str) -> int:
        """Delete all items in a category. Returns count deleted."""
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM knowledge WHERE category=?", (category,))
            conn.commit()
            count = cursor.rowcount
        self._log(f"Deleted {count} items from category '{category}'")
        return count

    # ── Export / Import ─────────────────────────────────────────────────────────
    def export_all(self, output_path: str | None = None) -> str:
        """Export all knowledge to JSON. Returns the file path."""
        items = self.get_all(limit=10000)
        export_data = {
            "exported_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "total_items": len(items),
            "items": items
        }
        if output_path is None:
            ts = time.strftime("%Y%m%d_%H%M%S")
            output_path = str(BASE_DIR / "config" / f"knowledge_export_{ts}.json")

        Path(output_path).write_text(json.dumps(export_data, indent=2, default=str), encoding="utf-8")
        self._log(f"Exported {len(items)} items to {output_path}")
        return output_path

    def import_from_json(self, json_path: str) -> int:
        """Import knowledge items from a JSON export file. Returns count imported."""
        data = json.loads(Path(json_path).read_text(encoding="utf-8"))
        items = data.get("items", [])
        imported = 0
        for item in items:
            try:
                tags = json.loads(item.get("tags", "[]")) if isinstance(item.get("tags"), str) else item.get("tags", [])
                self.save(
                    value=item["value"],
                    category=item.get("category", "general"),
                    key=item.get("key"),
                    tags=tags,
                    source=item.get("source", "import"),
                    confidence=float(item.get("confidence", 1.0)),
                )
                imported += 1
            except Exception as e:
                self._log(f"Skipped item during import: {e}")
        self._log(f"Imported {imported} items from {json_path}")
        return imported

    # ── Stats ───────────────────────────────────────────────────────────────────
    def get_stats(self) -> dict:
        """Return knowledge base statistics."""
        with self._connect() as conn:
            total = conn.execute("SELECT COUNT(*) FROM knowledge").fetchone()[0]
            by_category = conn.execute(
                "SELECT category, COUNT(*) as cnt FROM knowledge GROUP BY category ORDER BY cnt DESC"
            ).fetchall()
            most_accessed = conn.execute(
                "SELECT key, access_count FROM knowledge ORDER BY access_count DESC LIMIT 5"
            ).fetchall()
        return {
            "total_items": total,
            "db_path": str(DB_PATH),
            "by_category": {row[0]: row[1] for row in by_category},
            "most_accessed": [{"key": r[0], "count": r[1]} for r in most_accessed],
        }


# Singleton
knowledge_db = KnowledgeDatabase()
