from typing import Annotated
from uuid import UUID

from fastapi import APIRouter
from loguru import logger
from pydantic import BaseModel, StringConstraints

from app.services import chat

router = APIRouter(prefix="/api", tags=["web"])
log = logger.bind(service="web")


class ChatMessage(BaseModel):
    session_id: UUID
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class ChatReply(BaseModel):
    reply: str


@router.post("/chat")
async def send_message(body: ChatMessage) -> ChatReply:
    log.info("Browser chat message received ({} characters)", len(body.message))
    with logger.contextualize(service="web"):
        return ChatReply(reply=await chat.reply(f"web:{body.session_id}", body.message))
