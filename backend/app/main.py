from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.controllers.chat_controller import router as chat_router
from backend.app.controllers.health_controller import router as health_router
from backend.app.core.config import get_frontend_origins
from backend.app.repositories.chat_repository import ChatRepository
from backend.app.services.chat_service import ChatService
from backend.app.services.graph_service import (
    close_checkpointer_connection,
    graph,
    temporary_graph,
)


def create_app(chat_service: ChatService | None = None) -> FastAPI:
    service = (
        chat_service
        if chat_service is not None
        else ChatService(
            repository=ChatRepository(graph),
            persistent_graph=graph,
            temporary_graph=temporary_graph,
        )
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
        yield
        if chat_service is None:
            close_checkpointer_connection()

    application = FastAPI(title="ChatGPT API", lifespan=lifespan)
    application.state.chat_service = service
    application.add_middleware(
        CORSMiddleware,
        allow_origins=get_frontend_origins(),
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    application.include_router(health_router)
    application.include_router(chat_router)
    return application


app = create_app()
