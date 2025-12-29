"""History storage implementations."""

from __future__ import annotations

import json
import sqlite3
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from .types import Turn


class StorageError(Exception):
    """Storage operation error."""

    pass


class IHistoryStorage(ABC):
    """History storage interface."""

    @abstractmethod
    def save(self, turn: Turn) -> None:
        """Save a turn to storage."""
        pass

    @abstractmethod
    def get_by_session(self, session_id: str) -> List[Turn]:
        """Get all turns for a session."""
        pass

    @abstractmethod
    def get_recent(self, n: int) -> List[Turn]:
        """Get n most recent turns."""
        pass

    @abstractmethod
    def search_text(self, query: str, limit: int = 10) -> List[Turn]:
        """Search turns by text content."""
        pass

    @abstractmethod
    def delete_session(self, session_id: str) -> None:
        """Delete all turns for a session."""
        pass

    @abstractmethod
    def close(self) -> None:
        """Close the storage connection."""
        pass


class SQLiteStorage(IHistoryStorage):
    """SQLite-based history storage."""

    def __init__(self, db_path: Path):
        """Initialize storage.

        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self) -> None:
        """Create database tables if they don't exist."""
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS turns (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                role TEXT NOT NULL,
                text TEXT NOT NULL,
                audio_path TEXT,
                token_count INTEGER DEFAULT 0,
                metadata TEXT,
                UNIQUE(id)
            )
            """
        )
        self.conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_session_id
            ON turns(session_id)
            """
        )
        self.conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_timestamp
            ON turns(timestamp DESC)
            """
        )
        self.conn.commit()

    def save(self, turn: Turn) -> None:
        """Save a turn to storage."""
        try:
            self.conn.execute(
                """
                INSERT OR REPLACE INTO turns
                (id, session_id, timestamp, role, text, audio_path, token_count, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    turn.id,
                    turn.session_id,
                    turn.timestamp.isoformat(),
                    turn.role,
                    turn.text,
                    str(turn.audio_path) if turn.audio_path else None,
                    turn.token_count,
                    json.dumps(turn.metadata),
                ),
            )
            self.conn.commit()
        except sqlite3.Error as e:
            raise StorageError(f"Failed to save turn: {e}")

    def get_by_session(self, session_id: str) -> List[Turn]:
        """Get all turns for a session."""
        try:
            cursor = self.conn.execute(
                """
                SELECT * FROM turns
                WHERE session_id = ?
                ORDER BY timestamp ASC
                """,
                (session_id,),
            )
            return [self._row_to_turn(row) for row in cursor.fetchall()]
        except sqlite3.Error as e:
            raise StorageError(f"Failed to get turns: {e}")

    def get_recent(self, n: int) -> List[Turn]:
        """Get n most recent turns."""
        try:
            cursor = self.conn.execute(
                """
                SELECT * FROM turns
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                (n,),
            )
            return [self._row_to_turn(row) for row in cursor.fetchall()]
        except sqlite3.Error as e:
            raise StorageError(f"Failed to get recent turns: {e}")

    def search_text(self, query: str, limit: int = 10) -> List[Turn]:
        """Search turns by text content."""
        try:
            # Simple LIKE search (can be improved with FTS later)
            cursor = self.conn.execute(
                """
                SELECT * FROM turns
                WHERE text LIKE ?
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                (f"%{query}%", limit),
            )
            return [self._row_to_turn(row) for row in cursor.fetchall()]
        except sqlite3.Error as e:
            raise StorageError(f"Failed to search turns: {e}")

    def delete_session(self, session_id: str) -> None:
        """Delete all turns for a session."""
        try:
            self.conn.execute(
                "DELETE FROM turns WHERE session_id = ?",
                (session_id,),
            )
            self.conn.commit()
        except sqlite3.Error as e:
            raise StorageError(f"Failed to delete session: {e}")

    def close(self) -> None:
        """Close the database connection."""
        if self.conn:
            self.conn.close()

    def _row_to_turn(self, row: sqlite3.Row) -> Turn:
        """Convert database row to Turn object."""
        return Turn(
            id=row["id"],
            session_id=row["session_id"],
            timestamp=datetime.fromisoformat(row["timestamp"]),
            role=row["role"],
            text=row["text"],
            audio_path=Path(row["audio_path"]) if row["audio_path"] else None,
            token_count=row["token_count"],
            metadata=json.loads(row["metadata"]) if row["metadata"] else {},
        )


class MockHistoryStorage(IHistoryStorage):
    """Mock storage for testing."""

    def __init__(self):
        """Initialize mock storage."""
        self.turns: List[Turn] = []

    def save(self, turn: Turn) -> None:
        """Save a turn."""
        # Remove existing turn with same ID
        self.turns = [t for t in self.turns if t.id != turn.id]
        self.turns.append(turn)

    def get_by_session(self, session_id: str) -> List[Turn]:
        """Get all turns for a session."""
        return [t for t in self.turns if t.session_id == session_id]

    def get_recent(self, n: int) -> List[Turn]:
        """Get n most recent turns."""
        sorted_turns = sorted(self.turns, key=lambda t: t.timestamp, reverse=True)
        return sorted_turns[:n]

    def search_text(self, query: str, limit: int = 10) -> List[Turn]:
        """Search turns by text content."""
        matches = [t for t in self.turns if query.lower() in t.text.lower()]
        sorted_matches = sorted(matches, key=lambda t: t.timestamp, reverse=True)
        return sorted_matches[:limit]

    def delete_session(self, session_id: str) -> None:
        """Delete all turns for a session."""
        self.turns = [t for t in self.turns if t.session_id != session_id]

    def close(self) -> None:
        """Close (no-op for mock)."""
        pass
