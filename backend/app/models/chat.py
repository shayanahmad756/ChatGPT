from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_MESSAGE_LENGTH = 20_000
MAX_TEMPORARY_HISTORY = 100


class APIModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class ToolActivity(APIModel):
    id: str
    name: str
    query: str = ""
    result: str = ""


class ChatMessage(APIModel):
    id: str
    role: Literal["user", "assistant"]
    content: str
    tools: list[ToolActivity] = Field(default_factory=list)


class ChatSummary(APIModel):
    id: str
    title: str
    updated_at: int = Field(alias="updatedAt")


class ChatDetail(ChatSummary):
    messages: list[ChatMessage]


class HistoryMessage(APIModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=MAX_MESSAGE_LENGTH)


class MessageRequest(APIModel):
    text: str = Field(min_length=1, max_length=MAX_MESSAGE_LENGTH)
    temporary: bool = False
    history: list[HistoryMessage] = Field(
        default_factory=list,
        max_length=MAX_TEMPORARY_HISTORY,
    )

    @field_validator("text")
    @classmethod
    def require_nonblank_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Message text cannot be empty.")
        return value
