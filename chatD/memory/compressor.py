"""Context compression implementations."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List

from .types import CompressResult, Turn


class ICompressor(ABC):
    """Compressor interface."""

    @abstractmethod
    def compress(self, turns: List[Turn], keep_recent: int) -> CompressResult:
        """Compress a list of turns.

        Args:
            turns: List of turns to compress
            keep_recent: Number of recent turns to keep uncompressed

        Returns:
            CompressResult with compressed data
        """
        pass


class TruncateCompressor(ICompressor):
    """Simple truncation-based compressor.

    This compressor simply discards old turns and keeps the most recent ones.
    It's fast and doesn't require any LLM calls.
    """

    def compress(self, turns: List[Turn], keep_recent: int) -> CompressResult:
        """Compress by truncating old turns.

        Args:
            turns: List of turns to compress
            keep_recent: Number of recent turns to keep

        Returns:
            CompressResult with kept turns
        """
        if len(turns) <= keep_recent:
            # No compression needed
            total_tokens = sum(t.token_count for t in turns)
            return CompressResult(
                summary=None,
                kept_turns=turns.copy(),
                removed_count=0,
                original_tokens=total_tokens,
                compressed_tokens=total_tokens,
            )

        # Keep the most recent turns
        kept_turns = turns[-keep_recent:] if keep_recent > 0 else []
        removed_turns = turns[:-keep_recent] if keep_recent > 0 else turns

        original_tokens = sum(t.token_count for t in turns)
        compressed_tokens = sum(t.token_count for t in kept_turns)

        return CompressResult(
            summary=None,
            kept_turns=kept_turns,
            removed_count=len(removed_turns),
            original_tokens=original_tokens,
            compressed_tokens=compressed_tokens,
        )


class SummaryCompressor(ICompressor):
    """LLM-based summary compressor.

    This compressor uses an LLM to generate a summary of old turns,
    then keeps the summary plus recent turns.
    """

    def __init__(self, thinker=None, max_summary_tokens: int = 500):
        """Initialize summary compressor.

        Args:
            thinker: Thinker instance for generating summaries
            max_summary_tokens: Maximum tokens for summary
        """
        self.thinker = thinker
        self.max_summary_tokens = max_summary_tokens

    def compress(self, turns: List[Turn], keep_recent: int) -> CompressResult:
        """Compress by summarizing old turns.

        Args:
            turns: List of turns to compress
            keep_recent: Number of recent turns to keep

        Returns:
            CompressResult with summary and kept turns
        """
        if len(turns) <= keep_recent:
            # No compression needed
            total_tokens = sum(t.token_count for t in turns)
            return CompressResult(
                summary=None,
                kept_turns=turns.copy(),
                removed_count=0,
                original_tokens=total_tokens,
                compressed_tokens=total_tokens,
            )

        # Split into to_summarize and to_keep
        to_summarize = turns[:-keep_recent] if keep_recent > 0 else turns
        to_keep = turns[-keep_recent:] if keep_recent > 0 else []

        # Generate summary if thinker is available
        summary = None
        if self.thinker and to_summarize:
            try:
                summary = self._generate_summary(to_summarize)
            except Exception:
                # Fallback to truncation if summary fails
                pass

        original_tokens = sum(t.token_count for t in turns)
        compressed_tokens = sum(t.token_count for t in to_keep)
        if summary:
            # Rough estimate: 1 token ~= 4 chars
            compressed_tokens += len(summary) // 4

        return CompressResult(
            summary=summary,
            kept_turns=to_keep,
            removed_count=len(to_summarize),
            original_tokens=original_tokens,
            compressed_tokens=compressed_tokens,
        )

    def _generate_summary(self, turns: List[Turn]) -> str:
        """Generate summary of turns using LLM.

        Args:
            turns: Turns to summarize

        Returns:
            Summary text
        """
        if not self.thinker:
            return ""

        # Build prompt
        conversation_text = "\n\n".join(
            [f"{t.role.upper()}: {t.text}" for t in turns]
        )

        prompt = f"""请用1-2段话总结以下对话的关键内容和上下文：

{conversation_text}

总结："""

        from ..core.types import Message, MessageRole, ThinkRequest

        request = ThinkRequest(
            messages=[Message(role=MessageRole.USER, content=prompt)],
            max_tokens=self.max_summary_tokens,
            temperature=0.3,
            output_audio=False,
        )

        try:
            response = self.thinker.think(request)
            return response.text.strip()
        except Exception:
            # Return empty summary on failure
            return ""
