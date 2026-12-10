from datetime import datetime, timezone
from typing import Any

from backend.app.models.chat import ChatMessage, ChatSummary, ToolActivity
from backend.app.utils.messages import message_text


def chat_config(chat_id: str) -> dict[str, dict[str, str]]:
    return {"configurable": {"thread_id": chat_id}}


class ChatRepository:
    def __init__(self, graph: Any):
        self.graph = graph

    def saved_chat_timestamps(self) -> dict[str, int]:
        timestamps: dict[str, int] = {}
        for checkpoint in self.graph.checkpointer.list(None):
            thread_id = checkpoint.config.get("configurable", {}).get("thread_id")
            if not isinstance(thread_id, str):
                continue
            timestamp = self._checkpoint_timestamp(checkpoint)
            timestamps[thread_id] = max(timestamps.get(thread_id, 0), timestamp)
        return timestamps

    def chat_messages(self, chat_id: str) -> list[ChatMessage]:
        state = self.graph.get_state(chat_config(chat_id))
        raw_messages = state.values.get("messages", [])
        messages: list[ChatMessage] = []
        pending_tools: list[ToolActivity] = []
        tool_positions: dict[str, int] = {}

        for index, message in enumerate(raw_messages):
            message_type = getattr(message, "type", "")
            message_id = str(getattr(message, "id", None) or f"{chat_id}:{index}")

            if message_type == "human":
                messages.append(
                    ChatMessage(
                        id=message_id,
                        role="user",
                        content=message_text(message.content),
                    )
                )
            elif message_type == "ai":
                for call_index, call in enumerate(
                    getattr(message, "tool_calls", []) or []
                ):
                    tool_id = str(
                        call.get("id") or f"{message_id}:tool:{call_index}"
                    )
                    tool = ToolActivity(
                        id=tool_id,
                        name=str(call.get("name") or "tool"),
                        query=str(call.get("args", {}).get("query") or ""),
                    )
                    tool_positions[tool_id] = len(pending_tools)
                    pending_tools.append(tool)

                content = message_text(getattr(message, "content", ""))
                if content:
                    messages.append(
                        ChatMessage(
                            id=message_id,
                            role="assistant",
                            content=content,
                            tools=pending_tools,
                        )
                    )
                    pending_tools = []
                    tool_positions = {}
            elif message_type == "tool":
                tool_id = str(getattr(message, "tool_call_id", ""))
                position = tool_positions.get(tool_id)
                if position is not None:
                    pending_tools[position].result = message_text(message.content)[:500]

        if pending_tools:
            messages.append(
                ChatMessage(
                    id=f"{chat_id}:pending-tools",
                    role="assistant",
                    content="",
                    tools=pending_tools,
                )
            )
        return messages

    @staticmethod
    def chat_title(messages: list[ChatMessage], fallback: str) -> str:
        for message in messages:
            if message.role == "user":
                return message.content[:40] or fallback
        return fallback

    def chat_summary(self, chat_id: str, updated_at: int) -> ChatSummary:
        messages = self.chat_messages(chat_id)
        return ChatSummary(
            id=chat_id,
            title=self.chat_title(messages, chat_id),
            updated_at=updated_at,
        )

    @staticmethod
    def _checkpoint_timestamp(checkpoint: Any) -> int:
        raw_timestamp = checkpoint.checkpoint.get("ts")
        if isinstance(raw_timestamp, datetime):
            timestamp = raw_timestamp
        elif isinstance(raw_timestamp, str):
            try:
                timestamp = datetime.fromisoformat(raw_timestamp.replace("Z", "+00:00"))
            except ValueError:
                return 0
        else:
            return 0

        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        return int(timestamp.timestamp() * 1000)
