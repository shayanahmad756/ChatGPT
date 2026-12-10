from fastapi import APIRouter, HTTPException, Path, Request
from fastapi.responses import StreamingResponse

from backend.app.models.chat import ChatDetail, ChatSummary, MessageRequest
from backend.app.services.chat_service import ChatService

router = APIRouter(prefix="/api/chats", tags=["chats"])


def _chat_service(request: Request) -> ChatService:
    return request.app.state.chat_service


@router.post("", response_model=ChatSummary)
def create_chat(request: Request) -> ChatSummary:
    return _chat_service(request).create_chat()


@router.get("", response_model=list[ChatSummary])
def list_chats(request: Request) -> list[ChatSummary]:
    return _chat_service(request).list_chats()


@router.get("/{chat_id}", response_model=ChatDetail)
def get_chat(
    request: Request,
    chat_id: str = Path(min_length=1, max_length=128),
) -> ChatDetail:
    chat = _chat_service(request).get_chat(chat_id)
    if chat is None:
        raise HTTPException(status_code=404, detail="Chat not found.")
    return chat


@router.post(
    "/{chat_id}/messages",
    response_class=StreamingResponse,
)
def send_message(
    request: Request,
    payload: MessageRequest,
    chat_id: str = Path(min_length=1, max_length=128),
) -> StreamingResponse:
    service = _chat_service(request)
    if not payload.temporary and payload.history:
        raise HTTPException(
            status_code=422,
            detail="History is only accepted for temporary chats.",
        )

    if not payload.temporary and not service.has_chat(chat_id):
        raise HTTPException(status_code=404, detail="Chat not found.")

    return StreamingResponse(
        service.stream_reply(chat_id, payload),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
