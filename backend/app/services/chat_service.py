import json
import logging
import threading
from datetime import datetime, timezone
from typing import Any, Iterator
from uuid import uuid4

from backend.app.models.chat import ChatDetail, ChatSummary, MessageRequest
from backend.app.repositories.chat_repository import ChatRepository, chat_config
from backend.app.utils.messages import message_text

logger = logging.getLogger(__name__)


class ChatService:
    def __init__(
        self,
        repository: ChatRepository,
        persistent_graph: Any,
        temporary_graph: Any,
    ):
        self.repository = repository
        self.persistent_graph = persistent_graph
        self.temporary_graph = temporary_graph
        self.draft_chats: dict[str, ChatSummary] = {}
        self.draft_lock = threading.Lock()

    def create_chat(self) -> ChatSummary:
        chat_id = f"chat-{uuid4().hex}"
        updated_at = int(datetime.now(timezone.utc).timestamp() * 1000)
        summary = ChatSummary(id=chat_id, title="New chat", updated_at=updated_at)
        with self.draft_lock:
            self.draft_chats[chat_id] = summary
        return summary

    def list_chats(self) -> list[ChatSummary]:
        timestamps = self.repository.saved_chat_timestamps()
        chats = [
            self.repository.chat_summary(chat_id, updated_at)
            for chat_id, updated_at in timestamps.items()
        ]
        return sorted(chats, key=lambda chat: chat.updated_at, reverse=True)

    def get_chat(self, chat_id: str) -> ChatDetail | None:
        timestamps = self.repository.saved_chat_timestamps()
        messages = (
            self.repository.chat_messages(chat_id) if chat_id in timestamps else []
        )
        if messages:
            with self.draft_lock:
                self.draft_chats.pop(chat_id, None)
            return ChatDetail(
                id=chat_id,
                title=self.repository.chat_title(messages, chat_id),
                updated_at=timestamps[chat_id],
                messages=messages,
            )

        with self.draft_lock:
            draft = self.draft_chats.get(chat_id)
        if draft is None:
            return None
        return ChatDetail(
            id=draft.id,
            title=draft.title,
            updated_at=draft.updated_at,
            messages=[],
        )

    def has_chat(self, chat_id: str) -> bool:
        if chat_id in self.repository.saved_chat_timestamps():
            return True
        with self.draft_lock:
            return chat_id in self.draft_chats

    def stream_reply(self, chat_id: str, request: MessageRequest) -> Iterator[str]:
        selected_graph = (
            self.temporary_graph if request.temporary else self.persistent_graph
        )
        if request.temporary:
            messages = [(item.role, item.content) for item in request.history]
            messages.append(("user", request.text))
            graph_input = {"messages": messages}
        else:
            graph_input = {"messages": [("user", request.text)]}

        try:
            for mode, data in selected_graph.stream(
                graph_input,
                chat_config(chat_id),
                stream_mode=["updates", "messages"],
            ):
                if mode == "updates":
                    for message in data.get("chat", {}).get("messages", []):
                        for call in getattr(message, "tool_calls", []) or []:
                            yield self._event(
                                "tool_start",
                                {
                                    "id": str(call.get("id") or ""),
                                    "name": str(call.get("name") or "tool"),
                                    "query": str(
                                        call.get("args", {}).get("query") or ""
                                    ),
                                },
                            )
                    for message in data.get("tools", {}).get("messages", []):
                        result = message_text(message.content)[:500]
                        yield self._event(
                            "tool_end",
                            {
                                "id": str(message.tool_call_id),
                                "result": result,
                            },
                        )
                    continue

                chunk, metadata = data
                if metadata.get("langgraph_node") == "chat" and isinstance(
                    chunk.content, str
                ):
                    yield self._event("token", {"text": chunk.content})

            if not request.temporary:
                with self.draft_lock:
                    self.draft_chats.pop(chat_id, None)
            yield self._event("done", {})
        except Exception:
            logger.exception("Chat stream failed for thread %s", chat_id)
            yield self._event(
                "error",
                {"message": "Could not get a reply. Please try again."},
            )
            yield self._event("done", {})

    @staticmethod
    def _event(event: str, payload: dict[str, Any]) -> str:
        data = json.dumps(payload, ensure_ascii=False)
        return f"event: {event}\ndata: {data}\n\n"
