"""Run the standalone Pipecat voice server with python -m app.services.voice."""

import threading

from pipecat.runner.run import main
from pipecat.runner.types import RunnerArguments, SmallWebRTCRunnerArguments
from pipecat.runner.utils import create_transport
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams

import app.settings  # Load the shared .env for the standalone runner.

from .gemini import warm_up
from .pipeline import run_bot, run_webrtc


async def bot(runner_args: RunnerArguments):
    """Expose the bot where the Pipecat development runner discovers it."""
    if isinstance(runner_args, SmallWebRTCRunnerArguments):
        await run_webrtc(runner_args)
        return

    # Keep the standalone Twilio mode for existing development workflows.
    transport = await create_transport(runner_args, {
        "twilio": lambda: FastAPIWebsocketParams(audio_in_enabled=True, audio_out_enabled=True),
    })
    await run_bot(transport, runner_args)


if __name__ == "__main__":
    threading.Thread(target=warm_up, daemon=True).start()
    main()
