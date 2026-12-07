"""Call pipelines shared by the Sahaya channels."""

from loguru import logger as base_logger
from pipecat.frames.frames import LLMRunFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.runner.types import RunnerArguments, SmallWebRTCRunnerArguments
from pipecat.transports.base_transport import BaseTransport, TransportParams
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport
from pipecat.turns.user_stop import SpeechTimeoutUserTurnStopStrategy
from pipecat.turns.user_turn_strategies import UserTurnStrategies

from app.services.prompt import GREETING_TRIGGER
from app.services.tools import TOOLS, CallContext, make_tools

from .gemini import make_llm
from .quiet import QuietMode

logger = base_logger.bind(service="voice")


async def run_bot(transport: BaseTransport, runner_args: RunnerArguments):
    # Channels that can message the caller (Telegram calls) pass a "send_chat" function: those calls get per-call
    # tools that remember what was found and can send it to the caller's chat. Other calls use the shared tools.
    body = getattr(runner_args, "body", None)
    send_chat = body.get("send_chat") if isinstance(body, dict) else None
    send_file = body.get("send_file") if isinstance(body, dict) else None  # official form PDFs
    tools = make_tools(CallContext(send=send_chat, send_file=send_file)) if send_chat else TOOLS
    llm = make_llm(tools)  # tools on the service, not the context: no reconnect before the greeting

    context = LLMContext(messages=[{"role": "user", "content": GREETING_TRIGGER}])
    # Gemini Live detects the end of the caller's turn itself. Pipecat's default local "Smart Turn" model would be
    # loaded again for every call (~3 s before the greeting), so a plain pause-based end of turn is used instead.
    aggregators = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(
            user_turn_strategies=UserTurnStrategies(stop=[SpeechTimeoutUserTurnStopStrategy()])
        ),
    )
    quiet = QuietMode()  # "stop talking" -> silent until the caller says "Sahaya"

    pipeline = Pipeline(
        [
            transport.input(),
            aggregators.user(),
            quiet.listener,
            llm,
            quiet.gate,
            transport.output(),
            aggregators.assistant(),
        ]
    )

    task = PipelineTask(pipeline, params=PipelineParams(enable_metrics=True))

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, client):
        logger.info("Caller connected")
        await task.queue_frames([LLMRunFrame()])

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        logger.info("Caller disconnected")
        await task.cancel()

    runner = PipelineRunner(handle_sigint=runner_args.handle_sigint)
    await runner.run(task)


async def run_webrtc(runner_args: SmallWebRTCRunnerArguments):
    transport = SmallWebRTCTransport(
        webrtc_connection=runner_args.webrtc_connection,
        params=TransportParams(audio_in_enabled=True, audio_out_enabled=True),
    )
    await run_bot(transport, runner_args)
