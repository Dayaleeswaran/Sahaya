"""STUN/TURN servers for browser voice calls.

Dialog, Mobitel and Hutch put phones behind carrier-grade NAT, so a call over mobile data
usually needs a TURN relay. STUN alone only works on Wi-Fi or the same machine.

Configure one of:
  CF_TURN_KEY_ID + CF_TURN_API_TOKEN   Cloudflare Realtime TURN (1 TB/month free), short-lived credentials
  TURN_URLS + TURN_USERNAME + TURN_CREDENTIAL   any fixed TURN server, e.g. self-hosted coturn
With neither set, calls use public STUN only.
"""

import asyncio
import os
import time

import aiohttp
from loguru import logger
from pipecat.transports.smallwebrtc.connection import IceServer

log = logger.bind(service="web")

DEFAULT_STUN = [{"urls": ["stun:stun.cloudflare.com:3478", "stun:stun.l.google.com:19302"]}]
CLOUDFLARE_URL = "https://rtc.live.cloudflare.com/v1/turn/keys/{key}/credentials/generate-ice-servers"
TTL = 24 * 3600  # Cloudflare credential lifetime
RENEW_BEFORE = 3600  # fetch new credentials an hour before they expire
RETRY_AFTER = 60  # after a failed fetch, use STUN only for a minute


class IceServers:
    def __init__(self):
        self._key = os.getenv("CF_TURN_KEY_ID", "").strip()
        self._token = os.getenv("CF_TURN_API_TOKEN", "").strip()
        self._servers: list[dict] = list(DEFAULT_STUN)
        self._expires = 0.0
        self._lock = asyncio.Lock()

        if not (self._key and self._token):
            urls = [u.strip() for u in os.getenv("TURN_URLS", "").split(",") if u.strip()]
            if urls:
                self._servers.append({
                    "urls": urls,
                    "username": os.getenv("TURN_USERNAME", ""),
                    "credential": os.getenv("TURN_CREDENTIAL", ""),
                })
            self._expires = float("inf")
            if not urls:
                log.warning("No TURN server configured: browser calls over mobile data may fail")

    async def browser(self) -> list[dict]:
        """RTCPeerConnection iceServers for the browser."""
        if time.time() >= self._expires:
            async with self._lock:
                if time.time() >= self._expires:
                    await self._refresh()
        return self._servers

    async def pipecat(self) -> list[IceServer]:
        """The same servers for the bot's side of the connection."""
        return [
            IceServer(urls=s["urls"], username=s.get("username"), credential=s.get("credential"))
            for s in await self.browser()
        ]

    async def _refresh(self):
        url = CLOUDFLARE_URL.format(key=self._key)
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8)) as session:
                async with session.post(
                    url, json={"ttl": TTL}, headers={"Authorization": f"Bearer {self._token}"}
                ) as response:
                    if response.status >= 400:
                        raise RuntimeError(f"HTTP {response.status}")
                    data = await response.json()
            servers = data.get("iceServers")
            servers = servers if isinstance(servers, list) else [servers]
            if not servers or not all(isinstance(s, dict) and s.get("urls") for s in servers):
                raise ValueError("Unexpected response")
            self._servers = servers
            self._expires = time.time() + TTL - RENEW_BEFORE
            log.info("Cloudflare TURN credentials refreshed")
        except (aiohttp.ClientError, TimeoutError, RuntimeError, ValueError) as error:
            log.error("Cloudflare TURN credentials failed, using STUN only ({})", error)
            self._servers = list(DEFAULT_STUN)
            self._expires = time.time() + RETRY_AFTER
