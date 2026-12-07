"""Twilio Media Stream transport and the outbound call utility."""

import os
from xml.sax.saxutils import quoteattr

import requests
from fastapi import WebSocket
from pipecat.runner.types import CallData, RunnerArguments
from pipecat.serializers.twilio import TwilioFrameSerializer
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport

from app.services.voice import pipeline
from app.settings import TwilioSettings, service_enabled

VOICE_PATH = "/twilio/voice"
MEDIA_PATH = "/twilio/media"


def media_url(settings: TwilioSettings) -> str:
    return "wss://" + settings.public_base_url.removeprefix("https://") + MEDIA_PATH


def connect_twiml(settings: TwilioSettings) -> str:
    return f"<Response><Connect><Stream url={quoteattr(media_url(settings))} /></Connect></Response>"


async def run_media(websocket: WebSocket, settings: TwilioSettings, call: CallData) -> None:
    serializer = TwilioFrameSerializer(
        stream_sid=call.stream_id,
        call_sid=call.call_id,
        account_sid=settings.account_sid,
        auth_token=settings.auth_token,
    )
    transport = FastAPIWebsocketTransport(
        websocket=websocket,
        params=FastAPIWebsocketParams(audio_in_enabled=True, audio_out_enabled=True, serializer=serializer),
    )
    await pipeline.run_bot(transport, RunnerArguments(call_data=call, session_id=call.call_id))


def dial(settings: TwilioSettings, from_number: str, destination: str) -> None:
    response = requests.post(
        f"https://api.twilio.com/2010-04-01/Accounts/{settings.account_sid}/Calls.json",
        auth=(settings.account_sid, settings.auth_token),
        data={"To": destination, "From": from_number, "Twiml": connect_twiml(settings)},
        timeout=30,
    )
    response.raise_for_status()


def main() -> None:
    if not service_enabled("TWILIO"):
        raise SystemExit("Set TWILIO_ENABLED=true to place a test call.")
    settings = TwilioSettings.from_env()
    from_number = os.getenv("TWILIO_NUMBER", "").strip()
    destination = (os.getenv("TWILIO_TEST_TO_NUMBER") or os.getenv("MY_PHONE", "")).strip()
    if not (settings.configured and from_number and destination):
        raise SystemExit("Set the Twilio account, public HTTPS URL, and both phone numbers in .env.")
    try:
        dial(settings, from_number, destination)
    except requests.RequestException as error:
        status = error.response.status_code if error.response is not None else "unreachable"
        raise SystemExit(f"Twilio could not place the call ({status}).") from None
    print("Twilio accepted the outbound call request.")


if __name__ == "__main__":
    main()
