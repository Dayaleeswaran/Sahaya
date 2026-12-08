from contextlib import asynccontextmanager
from functools import wraps

from aiortc.rtcdtlstransport import RTCCertificate
from loguru import logger
from OpenSSL import SSL
from pipecat.runner.types import SmallWebRTCRunnerArguments
from pipecat.transports.smallwebrtc.connection import SmallWebRTCConnection

from app.channels.turn import IceServers
from app.services.voice import pipeline
from app.tasks import BackgroundTasks

log = logger.bind(service="web")


@asynccontextmanager
async def chromium_dtls_compatibility():
    """Use DTLS 1.2 when OpenSSL 4.1's WebRTC handshake stalls in Chromium."""
    if not 0x40100000 <= SSL.OPENSSL_VERSION_NUMBER < 0x40200000:
        yield
        return

    original = RTCCertificate._create_ssl_context

    @wraps(original)
    def create_context(self, srtp_profiles):
        context = original(self, srtp_profiles)
        context.set_max_proto_version(0xFEFD)  # DTLS1_2_VERSION
        return context

    RTCCertificate._create_ssl_context = create_context
    try:
        yield
    finally:
        RTCCertificate._create_ssl_context = original


class WebCalls:
    def __init__(self, ice: IceServers | None = None):
        self.ice = ice or IceServers()
        self._peers: dict[str, SmallWebRTCConnection] = {}
        self._tasks = BackgroundTasks()

    async def offer(self, sdp: str, *, local: bool) -> dict[str, str]:
        lines = sdp.splitlines()
        if not lines or lines[0] != "v=0" or not any(line.startswith("m=audio ") for line in lines):
            raise ValueError("Expected an SDP offer with an audio track")
        if local:
            # Resolving Chromium's obfuscated local host candidates can stall a same-machine call.
            lines = [line for line in lines if not (line.startswith("a=candidate:") and ".local" in line)]
            sdp = "\r\n".join(lines) + "\r\n"

        peer = SmallWebRTCConnection(ice_servers=await self.ice.pipecat(), connection_timeout_secs=30)

        @peer.event_handler("closed")
        async def on_close(connection: SmallWebRTCConnection):
            if self._peers.pop(connection.pc_id, None) is not None:
                log.info("Browser voice call closed")

        try:
            await peer.initialize(sdp=sdp, type="offer")
            answer = peer.get_answer()
            if answer is None:
                raise RuntimeError("WebRTC did not produce an answer")
        except BaseException:
            await peer.disconnect()
            raise

        self._peers[peer.pc_id] = peer
        runner = SmallWebRTCRunnerArguments(webrtc_connection=peer, session_id=peer.pc_id)
        runner.handle_sigint = False
        self._tasks.start(self._run_pipeline(runner, peer.pc_id), service="voice", name="Browser voice pipeline")
        log.info("Browser voice offer accepted")
        return answer

    async def _run_pipeline(self, runner: SmallWebRTCRunnerArguments, peer_id: str):
        try:
            await pipeline.run_webrtc(runner)
        finally:
            await self.disconnect(peer_id)

    async def disconnect(self, peer_id: str):
        if peer := self._peers.pop(peer_id, None):
            await peer.disconnect()
            log.info("Browser voice call closed")

    async def close(self):
        for peer_id in tuple(self._peers):
            await self.disconnect(peer_id)
        await self._tasks.close()
