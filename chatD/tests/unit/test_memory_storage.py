"""Unit tests for memory storage."""

import tempfile
from datetime import datetime
from pathlib import Path

import pytest

from chatD.memory import (
    MockHistoryStorage,
    SQLiteStorage,
    StorageError,
    Turn,
)


class TestSQLiteStorage:
    """Test SQLite storage implementation."""

    @pytest.fixture
    def temp_db(self):
        """Create temporary database."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            storage = SQLiteStorage(db_path)
            yield storage
            storage.close()

    @pytest.fixture
    def sample_turn(self):
        """Create sample turn."""
        return Turn(
            id="turn-001",
            session_id="session-001",
            timestamp=datetime.now(),
            role="user",
            text="Hello, world!",
            token_count=10,
        )

    def test_save_and_retrieve(self, temp_db, sample_turn):
        """Test saving and retrieving a turn."""
        temp_db.save(sample_turn)

        turns = temp_db.get_by_session("session-001")
        assert len(turns) == 1
        assert turns[0].id == "turn-001"
        assert turns[0].text == "Hello, world!"

    def test_save_duplicate_id(self, temp_db, sample_turn):
        """Test saving turn with duplicate ID (should update)."""
        temp_db.save(sample_turn)

        # Update the turn
        sample_turn.text = "Updated text"
        temp_db.save(sample_turn)

        turns = temp_db.get_by_session("session-001")
        assert len(turns) == 1
        assert turns[0].text == "Updated text"

    def test_get_by_session_empty(self, temp_db):
        """Test getting turns for non-existent session."""
        turns = temp_db.get_by_session("nonexistent")
        assert len(turns) == 0

    def test_get_by_session_multiple(self, temp_db):
        """Test getting multiple turns for a session."""
        for i in range(3):
            turn = Turn(
                id=f"turn-{i}",
                session_id="session-001",
                timestamp=datetime.now(),
                role="user" if i % 2 == 0 else "assistant",
                text=f"Message {i}",
                token_count=5,
            )
            temp_db.save(turn)

        turns = temp_db.get_by_session("session-001")
        assert len(turns) == 3
        # Should be ordered by timestamp (ascending)
        assert turns[0].id == "turn-0"

    def test_get_recent_count(self, temp_db):
        """Test getting recent turns with limit."""
        for i in range(10):
            turn = Turn(
                id=f"turn-{i}",
                session_id=f"session-{i}",
                timestamp=datetime.now(),
                role="user",
                text=f"Message {i}",
                token_count=5,
            )
            temp_db.save(turn)

        recent = temp_db.get_recent(5)
        assert len(recent) == 5

    def test_get_recent_order(self, temp_db):
        """Test that recent turns are ordered by timestamp (descending)."""
        for i in range(3):
            turn = Turn(
                id=f"turn-{i}",
                session_id="session-001",
                timestamp=datetime.now(),
                role="user",
                text=f"Message {i}",
                token_count=5,
            )
            temp_db.save(turn)

        recent = temp_db.get_recent(3)
        # Most recent should be first
        assert recent[0].id == "turn-2"

    def test_search_text_found(self, temp_db):
        """Test searching for text that exists."""
        turn1 = Turn(
            id="turn-001",
            session_id="session-001",
            timestamp=datetime.now(),
            role="user",
            text="The quick brown fox",
            token_count=5,
        )
        turn2 = Turn(
            id="turn-002",
            session_id="session-001",
            timestamp=datetime.now(),
            role="user",
            text="The lazy dog",
            token_count=5,
        )
        temp_db.save(turn1)
        temp_db.save(turn2)

        results = temp_db.search_text("fox")
        assert len(results) == 1
        assert results[0].id == "turn-001"

    def test_search_text_partial(self, temp_db, sample_turn):
        """Test partial text matching."""
        temp_db.save(sample_turn)

        results = temp_db.search_text("world")
        assert len(results) == 1

    def test_search_text_not_found(self, temp_db, sample_turn):
        """Test searching for text that doesn't exist."""
        temp_db.save(sample_turn)

        results = temp_db.search_text("nonexistent")
        assert len(results) == 0

    def test_delete_session_cascade(self, temp_db):
        """Test deleting all turns for a session."""
        # Create turns for two sessions
        for session in ["session-001", "session-002"]:
            for i in range(3):
                turn = Turn(
                    id=f"{session}-turn-{i}",
                    session_id=session,
                    timestamp=datetime.now(),
                    role="user",
                    text=f"Message {i}",
                    token_count=5,
                )
                temp_db.save(turn)

        # Delete session-001
        temp_db.delete_session("session-001")

        # Verify session-001 is deleted
        session1_turns = temp_db.get_by_session("session-001")
        assert len(session1_turns) == 0

        # Verify session-002 still exists
        session2_turns = temp_db.get_by_session("session-002")
        assert len(session2_turns) == 3


class TestMockHistoryStorage:
    """Test mock storage implementation."""

    @pytest.fixture
    def mock_storage(self):
        """Create mock storage."""
        return MockHistoryStorage()

    @pytest.fixture
    def sample_turn(self):
        """Create sample turn."""
        return Turn(
            id="turn-001",
            session_id="session-001",
            timestamp=datetime.now(),
            role="user",
            text="Hello, world!",
            token_count=10,
        )

    def test_save_and_retrieve(self, mock_storage, sample_turn):
        """Test saving and retrieving with mock."""
        mock_storage.save(sample_turn)

        turns = mock_storage.get_by_session("session-001")
        assert len(turns) == 1
        assert turns[0].id == "turn-001"

    def test_save_replaces_existing(self, mock_storage, sample_turn):
        """Test that saving with same ID replaces existing."""
        mock_storage.save(sample_turn)

        sample_turn.text = "Updated"
        mock_storage.save(sample_turn)

        turns = mock_storage.get_by_session("session-001")
        assert len(turns) == 1
        assert turns[0].text == "Updated"

    def test_search_text(self, mock_storage, sample_turn):
        """Test text search."""
        mock_storage.save(sample_turn)

        results = mock_storage.search_text("world")
        assert len(results) == 1
        assert results[0].id == "turn-001"

    def test_delete_session(self, mock_storage):
        """Test deleting a session."""
        for i in range(3):
            turn = Turn(
                id=f"turn-{i}",
                session_id="session-001",
                timestamp=datetime.now(),
                role="user",
                text=f"Message {i}",
                token_count=5,
            )
            mock_storage.save(turn)

        mock_storage.delete_session("session-001")

        turns = mock_storage.get_by_session("session-001")
        assert len(turns) == 0
