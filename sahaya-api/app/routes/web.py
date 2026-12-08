from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from loguru import logger
from pydantic import BaseModel, StringConstraints

from app.channels.web import WebCalls
from app.services import chat

router = APIRouter(prefix="/api", tags=["web"])
log = logger.bind(service="web")


class ChatMessage(BaseModel):
    session_id: UUID
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class ChatReply(BaseModel):
    reply: str


class CallOffer(BaseModel):
    type: Literal["offer"]
    sdp: Annotated[str, StringConstraints(min_length=1, max_length=65536)]


class CallAnswer(BaseModel):
    type: Literal["answer"]
    sdp: str
    pc_id: str


@router.post("/chat")
async def send_message(body: ChatMessage) -> ChatReply:
    log.info("Browser chat message received ({} characters)", len(body.message))
    with logger.contextualize(service="web"):
        return ChatReply(reply=await chat.reply(f"web:{body.session_id}", body.message))


@router.get("/calls/ice")
async def call_ice_servers(request: Request) -> dict:
    """STUN/TURN servers for the browser's RTCPeerConnection (TURN is needed on mobile data)."""
    calls: WebCalls = request.app.state.web_calls
    return {"iceServers": await calls.ice.browser()}


@router.post("/calls/offer")
async def call_offer(body: CallOffer, request: Request) -> CallAnswer:
    calls: WebCalls = request.app.state.web_calls
    local = request.client is not None and request.client.host in {"127.0.0.1", "::1"}
    try:
        with logger.contextualize(service="web"):
            answer = await calls.offer(body.sdp, local=local)
    except (ValueError, AttributeError, IndexError) as error:
        log.warning("Browser voice offer rejected ({})", type(error).__name__)
        raise HTTPException(status_code=422, detail="Invalid WebRTC offer") from None
    except Exception as error:
        log.error("Browser voice offer failed ({})", type(error).__name__)
        raise HTTPException(status_code=503, detail="Could not start the voice call") from None
    return CallAnswer.model_validate(answer)


@router.delete("/calls/{peer_id}", status_code=204)
async def close_call(peer_id: str, request: Request) -> Response:
    calls: WebCalls = request.app.state.web_calls
    await calls.disconnect(peer_id)
    return Response(status_code=204)
