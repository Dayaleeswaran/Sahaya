"""Shared voice pipelines and speech synthesis for the Sahaya channels."""

import sys

# Windows consoles default to cp1252; Sinhala/Tamil text and Pipecat's banner need UTF-8.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")
