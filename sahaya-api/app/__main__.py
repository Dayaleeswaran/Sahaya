"""Start the Sahaya services enabled in the backend environment."""

import os
import signal
import subprocess
import sys
import time

from app.settings import API_DIR, service_enabled

HOST = "127.0.0.1"
SERVICES = (
    ("API", "app.main:app", 7861),
    ("TELEGRAM", "app.entrypoints.telegram:app", 7862),
    ("WHATSAPP", "app.entrypoints.whatsapp:app", 7863),
    ("TWILIO", "app.entrypoints.twilio:app", 7864),
)


def _start(target: str, port: int) -> subprocess.Popen:
    command = [
        sys.executable, "-m", "uvicorn", target,
        "--host", HOST, "--port", str(port), "--workers", "1",
    ]
    if os.name == "nt":
        return subprocess.Popen(command, cwd=API_DIR, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    return subprocess.Popen(command, cwd=API_DIR, start_new_session=True)


def _stop(processes: dict[subprocess.Popen, str]) -> None:
    running = [process for process in processes if process.poll() is None]
    for process in running:
        try:
            if os.name == "nt":
                process.send_signal(signal.CTRL_BREAK_EVENT)
            else:
                process.terminate()
        except OSError:
            # A Windows launcher without a console cannot deliver Ctrl+Break.
            if process.poll() is None:
                process.terminate()

    deadline = time.monotonic() + 25
    for process in running:
        try:
            process.wait(timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def main() -> int:
    enabled = [service for service in SERVICES if service_enabled(service[0], default=service[0] == "API")]
    if not enabled:
        print("No Sahaya services enabled. Check the *_ENABLED flags in sahaya-api/.env.")
        return 0

    stopping = False

    def request_stop(_signum, _frame):
        nonlocal stopping
        stopping = True

    signals = (signal.SIGINT, signal.SIGTERM)
    previous = {item: signal.signal(item, request_stop) for item in signals}
    processes: dict[subprocess.Popen, str] = {}
    failed = False
    try:
        for name, target, port in enabled:
            if stopping:
                break
            print(f"Starting {name} on {HOST}:{port}", flush=True)
            try:
                processes[_start(target, port)] = name
            except OSError as error:
                print(f"{name} could not start: {error}", file=sys.stderr, flush=True)
                failed = True

        while processes and not stopping:
            for process, name in tuple(processes.items()):
                if (code := process.poll()) is not None:
                    print(f"{name} exited with status {code}.", file=sys.stderr, flush=True)
                    processes.pop(process)
                    failed = failed or code != 0
            if processes:
                time.sleep(0.2)
    finally:
        try:
            _stop(processes)
        finally:
            for item, handler in previous.items():
                signal.signal(item, handler)

    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
