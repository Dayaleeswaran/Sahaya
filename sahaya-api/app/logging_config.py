"""Rotating application and channel logs for the FastAPI service."""

import logging
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from loguru import logger

CHANNELS = ("web", "voice", "vision", "telegram", "whatsapp")
LOG_FORMAT = "{time:YYYY-MM-DD HH:mm:ss.SSS Z} | {level:<8} | {name}:{line} | {message}"


def _configure_console() -> None:
    """Limit the default console output to operational messages."""
    try:
        logger.remove(0)
    except ValueError:
        return  # The process has already configured its own Loguru sinks.
    logger.add(sys.stderr, level="INFO", backtrace=False, diagnose=False)


def _channel_filter(channel):
    def matches(record):
        service = record["extra"].get("service")
        if service == channel:
            return True
        name = record["name"] or ""
        return channel == "voice" and name.startswith("pipecat.")

    return matches


class _ServerErrorHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        logger.bind(service="api").opt(exception=record.exc_info).log(
            record.levelname, "{}", record.getMessage()
        )


class _AccessPathFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        # Uvicorn's access record includes the WhatsApp verification token in the query.
        if isinstance(record.args, tuple) and len(record.args) == 5:
            address, method, target, protocol, status = record.args
            record.args = address, method, target.partition("?")[0], protocol, status
        return True


@contextmanager
def service_logging(log_dir: Path) -> Iterator[None]:
    """Keep diagnostics available across restarts and close sinks on shutdown."""
    _configure_console()
    log_dir.mkdir(parents=True, exist_ok=True)
    options = {
        "format": LOG_FORMAT,
        "level": "INFO",
        "rotation": "5 MB",
        "retention": "14 days",
        "encoding": "utf-8",
        "backtrace": False,
        "diagnose": False,
        "enqueue": True,
    }
    handlers = []
    server_logger = logging.getLogger("uvicorn.error")
    access_logger = logging.getLogger("uvicorn.access")
    server_errors = _ServerErrorHandler(level=logging.WARNING)
    access_paths = _AccessPathFilter()
    server_logger.addHandler(server_errors)
    access_logger.addFilter(access_paths)
    try:
        handlers.append(logger.add(log_dir / "api.log", **options))
        for channel in CHANNELS:
            handlers.append(
                logger.add(
                    log_dir / f"{channel}.log",
                    filter=_channel_filter(channel),
                    **options,
                )
            )
        yield
    finally:
        access_logger.removeFilter(access_paths)
        server_logger.removeHandler(server_errors)
        for handler in handlers:
            logger.remove(handler)
