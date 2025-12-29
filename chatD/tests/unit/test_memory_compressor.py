"""Unit tests for memory compressor."""

from datetime import datetime

import pytest

from chatD.memory import CompressResult, TruncateCompressor, Turn


class TestTruncateCompressor:
    """Test truncate compressor."""

    @pytest.fixture
    def compressor(self):
        """Create compressor instance."""
        return TruncateCompressor()

    @pytest.fixture
    def sample_turns(self):
        """Create sample turns."""
        turns = []
        for i in range(10):
            turn = Turn(
                id=f"turn-{i}",
                session_id="session-001",
                timestamp=datetime.now(),
                role="user" if i % 2 == 0 else "assistant",
                text=f"Message {i}",
                token_count=100,
            )
            turns.append(turn)
        return turns

    def test_compress_keep_recent(self, compressor, sample_turns):
        """Test keeping recent N turns."""
        result = compressor.compress(sample_turns, keep_recent=3)

        assert len(result.kept_turns) == 3
        assert result.removed_count == 7
        assert result.kept_turns[0].id == "turn-7"
        assert result.kept_turns[-1].id == "turn-9"

    def test_compress_all_removed(self, compressor):
        """Test when keep_recent > total turns."""
        turns = [
            Turn(
                id="turn-1",
                session_id="session-001",
                timestamp=datetime.now(),
                role="user",
                text="Message 1",
                token_count=50,
            ),
            Turn(
                id="turn-2",
                session_id="session-001",
                timestamp=datetime.now(),
                role="user",
                text="Message 2",
                token_count=50,
            ),
        ]

        result = compressor.compress(turns, keep_recent=5)

        # All turns should be kept
        assert len(result.kept_turns) == 2
        assert result.removed_count == 0
        assert result.original_tokens == result.compressed_tokens

    def test_compress_token_calculation(self, compressor, sample_turns):
        """Test token count calculation."""
        result = compressor.compress(sample_turns, keep_recent=3)

        # Original: 10 turns * 100 tokens = 1000
        assert result.original_tokens == 1000
        # Compressed: 3 turns * 100 tokens = 300
        assert result.compressed_tokens == 300

    def test_compress_zero_keep(self, compressor, sample_turns):
        """Test keeping zero turns."""
        result = compressor.compress(sample_turns, keep_recent=0)

        assert len(result.kept_turns) == 0
        assert result.removed_count == 10
        assert result.compressed_tokens == 0

    def test_compress_no_summary(self, compressor, sample_turns):
        """Test that truncate compressor doesn't produce summary."""
        result = compressor.compress(sample_turns, keep_recent=3)

        assert result.summary is None
