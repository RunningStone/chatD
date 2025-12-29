"""Context management for conversations."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import List, Optional

from ..core.types import Message, MessageRole
from .compressor import ICompressor, TruncateCompressor
from .storage import IHistoryStorage
from .types import ContextResult, Turn


class ContextManager:
    """Manages conversation context and history."""

    # Trigger words for history retrieval
    RETRIEVAL_TRIGGERS = [
        "之前",
        "上次",
        "刚才",
        "earlier",
        "before",
        "previously",
        "last time",
    ]

    def __init__(
        self,
        storage: IHistoryStorage,
        compressor: ICompressor | None = None,
        max_session_tokens: int = 8000,
        compress_threshold: int = 6000,
        recent_turns_keep: int = 3,
    ):
        """Initialize context manager.

        Args:
            storage: History storage implementation
            compressor: Compressor implementation (default: TruncateCompressor)
            max_session_tokens: Maximum tokens for session context
            compress_threshold: Token threshold to trigger compression
            recent_turns_keep: Number of recent turns to keep after compression
        """
        self.storage = storage
        self.compressor = compressor or TruncateCompressor()
        self.max_session_tokens = max_session_tokens
        self.compress_threshold = compress_threshold
        self.recent_turns_keep = recent_turns_keep

        # Session buffer (in-memory)
        self.session_buffer: List[Turn] = []
        self.current_session_id: str = self._generate_session_id()
        self.summary: Optional[str] = None

    def _generate_session_id(self) -> str:
        """Generate a new session ID."""
        return f"session-{uuid.uuid4().hex[:12]}"

    def new_session(self) -> str:
        """Start a new session.

        Returns:
            New session ID
        """
        # Clear current session
        self.session_buffer.clear()
        self.summary = None
        self.current_session_id = self._generate_session_id()
        return self.current_session_id

    def add_turn(self, user_message: Message, assistant_message: Message) -> None:
        """Add a conversation turn to history.

        Args:
            user_message: User's message
            assistant_message: Assistant's response
        """
        # Create user turn
        user_turn = Turn(
            id=f"turn-{uuid.uuid4().hex[:12]}",
            session_id=self.current_session_id,
            timestamp=user_message.timestamp,
            role="user",
            text=user_message.content,
            token_count=self._estimate_tokens(user_message.content),
        )

        # Create assistant turn
        assistant_turn = Turn(
            id=f"turn-{uuid.uuid4().hex[:12]}",
            session_id=self.current_session_id,
            timestamp=assistant_message.timestamp,
            role="assistant",
            text=assistant_message.content,
            token_count=self._estimate_tokens(assistant_message.content),
        )

        # Add to session buffer
        self.session_buffer.append(user_turn)
        self.session_buffer.append(assistant_turn)

        # Save to storage asynchronously (in real impl)
        try:
            self.storage.save(user_turn)
            self.storage.save(assistant_turn)
        except Exception:
            # Log error but continue
            pass

        # Check if compression is needed
        if self._should_compress():
            self._compress()

    def build_context(
        self,
        current_input: Optional[str] = None,
        system_prompt: str = "你是一个有用的AI助手。",
    ) -> ContextResult:
        """Build context for current request.

        Args:
            current_input: Current user input text
            system_prompt: System prompt to use

        Returns:
            ContextResult with messages and metadata
        """
        messages: List[Message] = []

        # Add system prompt
        messages.append(
            Message(
                role=MessageRole.SYSTEM,
                content=system_prompt,
            )
        )

        # Add summary if exists
        if self.summary:
            messages.append(
                Message(
                    role=MessageRole.SYSTEM,
                    content=f"之前对话的摘要：\n{self.summary}",
                )
            )

        # Check if retrieval is needed
        retrieved_turns: List[Turn] = []
        if current_input and self._should_retrieve(current_input):
            retrieved_turns = self._retrieve_relevant_history(current_input)
            if retrieved_turns:
                # Add retrieved context
                for turn in retrieved_turns:
                    role = MessageRole.USER if turn.role == "user" else MessageRole.ASSISTANT
                    messages.append(
                        Message(
                            role=role,
                            content=f"[历史] {turn.text}",
                            timestamp=turn.timestamp,
                        )
                    )

        # Add recent turns from session buffer
        for turn in self.session_buffer:
            role = MessageRole.USER if turn.role == "user" else MessageRole.ASSISTANT
            messages.append(
                Message(
                    role=role,
                    content=turn.text,
                    timestamp=turn.timestamp,
                )
            )

        # Calculate total tokens
        total_tokens = sum(
            self._estimate_tokens(msg.content) for msg in messages
        )

        return ContextResult(
            messages=messages,
            retrieved_turns=retrieved_turns,
            recent_turns=self.session_buffer.copy(),
            total_tokens=total_tokens,
        )

    def search_history(self, query: str, limit: int = 5) -> List[Turn]:
        """Search conversation history.

        Args:
            query: Search query
            limit: Maximum number of results

        Returns:
            List of matching turns
        """
        try:
            return self.storage.search_text(query, limit=limit)
        except Exception:
            return []

    def get_token_count(self) -> int:
        """Get current token count in session buffer.

        Returns:
            Total token count
        """
        return sum(turn.token_count for turn in self.session_buffer)

    def _should_retrieve(self, text: str) -> bool:
        """Check if text contains retrieval trigger words.

        Args:
            text: Input text to check

        Returns:
            True if retrieval should be triggered
        """
        text_lower = text.lower()
        return any(trigger in text_lower for trigger in self.RETRIEVAL_TRIGGERS)

    def _retrieve_relevant_history(self, query: str, limit: int = 3) -> List[Turn]:
        """Retrieve relevant history based on query.

        Args:
            query: Search query
            limit: Maximum number of results

        Returns:
            List of relevant turns
        """
        try:
            return self.storage.search_text(query, limit=limit)
        except Exception:
            return []

    def _should_compress(self) -> bool:
        """Check if compression should be triggered.

        Returns:
            True if compression is needed
        """
        current_tokens = self.get_token_count()
        return current_tokens >= self.compress_threshold

    def _compress(self) -> None:
        """Compress session buffer to reduce token count."""
        if not self.session_buffer:
            return

        try:
            result = self.compressor.compress(
                self.session_buffer,
                keep_recent=self.recent_turns_keep,
            )

            # Update session buffer
            self.session_buffer = result.kept_turns

            # Update or append summary
            if result.summary:
                if self.summary:
                    self.summary += f"\n\n{result.summary}"
                else:
                    self.summary = result.summary

        except Exception:
            # Log error but continue
            # In worst case, use simple truncation
            if len(self.session_buffer) > self.recent_turns_keep:
                self.session_buffer = self.session_buffer[-self.recent_turns_keep:]

    def _estimate_tokens(self, text: str) -> int:
        """Estimate token count for text.

        Args:
            text: Text to estimate

        Returns:
            Estimated token count (rough approximation)
        """
        # Rough estimate: ~1.3 tokens per word for Chinese/English mix
        # Can be improved with tiktoken later
        words = len(text.split())
        chars = len(text)
        # Average: word-based for English, char-based for Chinese
        return int(words * 1.3 + chars * 0.5)
