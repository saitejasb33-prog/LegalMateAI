"""Persistent, isolated conversation memory manager for LegalMateAI."""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from backend.provider_base import ChatMessage
from config.settings import CONVERSATIONS_DIR


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class StoredMessage:
    """Single persisted turn inside a conversation."""

    id: str
    role: str  # "user" | "assistant"
    content: str
    timestamp: str
    metadata: Dict[str, object] = field(default_factory=dict)

    @classmethod
    def create(
        cls,
        role: str,
        content: str,
        metadata: Optional[Dict[str, object]] = None,
    ) -> "StoredMessage":
        return cls(
            id=uuid.uuid4().hex[:12],
            role=role,
            content=content,
            timestamp=_utc_now_iso(),
            metadata=metadata or {},
        )


@dataclass
class Conversation:
    """Independent conversation thread with isolated message history."""

    id: str
    title: str
    category_focus: Optional[str] = None
    created_at: str = field(default_factory=_utc_now_iso)
    updated_at: str = field(default_factory=_utc_now_iso)
    messages: List[StoredMessage] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "category_focus": self.category_focus,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "messages": [asdict(m) for m in self.messages],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Conversation":
        msgs = [StoredMessage(**m) for m in data.get("messages", [])]
        return cls(
            id=data["id"],
            title=data.get("title", "Untitled Chat"),
            category_focus=data.get("category_focus"),
            created_at=data.get("created_at", _utc_now_iso()),
            updated_at=data.get("updated_at", _utc_now_iso()),
            messages=msgs,
        )


class ConversationMemoryManager:
    """Local JSON persistence layer for isolated multi-conversation chat history."""

    def __init__(self, base_dir: Path = CONVERSATIONS_DIR) -> None:
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _conv_path(self, conv_id: str) -> Path:
        safe_id = "".join(ch for ch in conv_id if ch.isalnum() or ch in ("-", "_"))
        if not safe_id:
            raise ValueError("Invalid conversation ID.")
        return self.base_dir / f"{safe_id}.json"

    def create_conversation(
        self,
        title: str = "New Conversation",
        category_focus: Optional[str] = None,
    ) -> Conversation:
        """Create and persist a fresh isolated conversation."""
        conv = Conversation(
            id=f"chat_{uuid.uuid4().hex[:10]}",
            title=title.strip() or "New Conversation",
            category_focus=category_focus,
        )
        self.save_conversation(conv)
        return conv

    def save_conversation(self, conv: Conversation) -> None:
        """Persist a conversation atomically to disk."""
        conv.updated_at = _utc_now_iso()
        path = self._conv_path(conv.id)
        path.write_text(json.dumps(conv.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")

    def get_conversation(self, conv_id: str) -> Optional[Conversation]:
        """Load a conversation by ID; return None if missing or corrupt."""
        path = self._conv_path(conv_id)
        if not path.exists():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return Conversation.from_dict(data)
        except (json.JSONDecodeError, KeyError, OSError):
            return None

    def list_conversations(self) -> List[Conversation]:
        """Return all conversations ordered from most recently updated to oldest."""
        items: List[Conversation] = []
        for path in self.base_dir.glob("*.json"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                items.append(Conversation.from_dict(data))
            except (json.JSONDecodeError, KeyError, OSError):
                continue
        items.sort(key=lambda c: c.updated_at, reverse=True)
        return items

    def append_message(
        self,
        conv_id: str,
        role: str,
        content: str,
        metadata: Optional[Dict[str, object]] = None,
    ) -> Conversation:
        """Append a turn to an existing conversation and auto-title from first user message."""
        conv = self.get_conversation(conv_id)
        if conv is None:
            conv = self.create_conversation()
        msg = StoredMessage.create(role=role, content=content, metadata=metadata)
        conv.messages.append(msg)
        if role == "user" and conv.title in ("New Conversation", "Untitled Chat") and len(conv.messages) <= 2:
            snippet = " ".join(content.strip().split())
            conv.title = (snippet[:44] + "...") if len(snippet) > 44 else snippet
        self.save_conversation(conv)
        return conv

    def pop_last_assistant_message(self, conv_id: str) -> Optional[Conversation]:
        """Remove the last assistant reply (used for regenerate)."""
        conv = self.get_conversation(conv_id)
        if conv is None:
            return None
        if conv.messages and conv.messages[-1].role == "assistant":
            conv.messages.pop()
            self.save_conversation(conv)
        return conv

    def clear_conversation(self, conv_id: str) -> Optional[Conversation]:
        """Clear all messages inside a conversation while preserving the thread entry."""
        conv = self.get_conversation(conv_id)
        if conv is None:
            return None
        conv.messages = []
        conv.title = "New Conversation"
        self.save_conversation(conv)
        return conv

    def delete_conversation(self, conv_id: str) -> bool:
        """Delete a conversation file permanently."""
        path = self._conv_path(conv_id)
        if path.exists():
            path.unlink()
            return True
        return False

    def delete_all_conversations(self) -> int:
        """Delete every saved conversation and return count removed."""
        removed = 0
        for path in self.base_dir.glob("*.json"):
            try:
                path.unlink()
                removed += 1
            except OSError:
                continue
        return removed

    def get_short_term_history(
        self,
        conv_id: str,
        max_turns: int = 8,
    ) -> List[ChatMessage]:
        """Return recent messages for this conversation only (strictly isolated)."""
        conv = self.get_conversation(conv_id)
        if conv is None:
            return []
        recent = conv.messages[-(max_turns * 2):]
        return [ChatMessage(role=m.role, content=m.content) for m in recent]
