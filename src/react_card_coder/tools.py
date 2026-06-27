"""Tools available to the coding agent."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .screenshots import capture_card_screenshots, capture_card_screenshots_async

SERVER_PORT = 5173
SERVER_HOST = "127.0.0.1"
SERVER_URL = f"http://{SERVER_HOST}:{SERVER_PORT}/"

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_WEBSITE_DIR = _PROJECT_ROOT / "website"
_SCRIPT_FILE = _WEBSITE_DIR / "script.js"
_SCREENSHOTS_DIR = _PROJECT_ROOT / "screenshots"
_STATE_FILE = _PROJECT_ROOT / ".react_card_coder_server.json"


def start_static_server() -> str:
    """Start the local static server for the website."""
    state = _read_state()
    pid = _state_pid(state)
    if pid is not None and _is_process_running(pid):
        return f"Static server is already running at {SERVER_URL} with PID {pid}."
    if _is_server_responding():
        return f"Static server is already responding at {SERVER_URL}."

    _clear_stale_state()

    if not _WEBSITE_DIR.is_dir():
        raise RuntimeError(f"Website directory was not found: {_WEBSITE_DIR}")

    launch_pid = _start_server_process()
    pid = _resolve_server_pid(launch_pid)
    _write_state({"pid": pid, "url": SERVER_URL})
    return f"Started static server at {SERVER_URL} with PID {pid}."


def stop_static_server() -> str:
    """Stop the local static server for the website."""
    state = _read_state()
    pid = _state_pid(state)
    if pid is None:
        return "Static server is not running."

    if not _is_process_running(pid):
        _clear_stale_state()
        return "Static server was not running; removed stale server state."

    _terminate_process(pid)
    _clear_stale_state()
    return f"Stopped static server with PID {pid}."


def capture_screenshots() -> str:
    """Start the website server, capture card screenshots, then stop the server."""
    start_message = start_static_server()
    try:
        front_path, hover_path = capture_card_screenshots(
            url=SERVER_URL,
            output_dir=_SCREENSHOTS_DIR,
        )
    finally:
        stop_message = stop_static_server()

    return (
        f"{start_message}\n"
        f"Saved default screenshot to {front_path}.\n"
        f"Saved hover screenshot to {hover_path}.\n"
        f"{stop_message}"
    )


def read_script_file() -> str:
    """Read the website script file."""
    if not _SCRIPT_FILE.is_file():
        raise RuntimeError(f"Website script file was not found: {_SCRIPT_FILE}")

    return _SCRIPT_FILE.read_text(encoding="utf-8")


def write_script_file(content: str) -> str:
    """Overwrite the website script file."""
    if not _WEBSITE_DIR.is_dir():
        raise RuntimeError(f"Website directory was not found: {_WEBSITE_DIR}")

    _SCRIPT_FILE.write_text(content, encoding="utf-8")
    return f"Wrote website script file: {_SCRIPT_FILE}"


async def capture_screenshots_async() -> str:
    """Start the website server, capture card screenshots, then stop the server."""
    start_message = start_static_server()
    try:
        front_path, hover_path = await capture_card_screenshots_async(
            url=SERVER_URL,
            output_dir=_SCREENSHOTS_DIR,
        )
    finally:
        stop_message = stop_static_server()

    return (
        f"{start_message}\n"
        f"Saved default screenshot to {front_path}.\n"
        f"Saved hover screenshot to {hover_path}.\n"
        f"{stop_message}"
    )


def _start_server_process() -> int:
    if os.name == "nt":
        return _start_windows_server_process()

    process = subprocess.Popen(
        [
            _server_python(),
            "-m",
            "http.server",
            str(SERVER_PORT),
            "--bind",
            SERVER_HOST,
            "--directory",
            str(_WEBSITE_DIR),
        ],
        cwd=_PROJECT_ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=_server_creation_flags(),
        start_new_session=os.name != "nt",
    )
    return process.pid


def _start_windows_server_process() -> int:
    script = (
        "$process = Start-Process "
        f"-FilePath {_powershell_quote(_server_python())} "
        "-ArgumentList @("
        "'-m',"
        "'http.server',"
        f"{_powershell_quote(str(SERVER_PORT))},"
        "'--bind',"
        f"{_powershell_quote(SERVER_HOST)},"
        "'--directory',"
        f"{_powershell_quote(str(_WEBSITE_DIR))}"
        ") "
        f"-WorkingDirectory {_powershell_quote(str(_PROJECT_ROOT))} "
        "-WindowStyle Hidden "
        "-PassThru; "
        "$process.Id"
    )
    result = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-Command",
            script,
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip())

    return int(result.stdout.strip())


def _powershell_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _server_python() -> str:
    base_executable = getattr(sys, "_base_executable", "")
    return base_executable if isinstance(base_executable, str) else sys.executable


def _resolve_server_pid(launch_pid: int) -> int:
    _wait_until_ready()
    if os.name != "nt":
        return launch_pid

    pid = _find_windows_listener_pid()
    return pid if pid is not None else launch_pid


def _find_windows_listener_pid() -> int | None:
    result = subprocess.run(
        ["netstat", "-ano", "-p", "tcp"],
        check=False,
        capture_output=True,
        text=True,
    )
    for line in result.stdout.splitlines():
        parts = line.split()
        if len(parts) < 5:
            continue
        local_address, state, pid = parts[1], parts[3], parts[4]
        if local_address == f"{SERVER_HOST}:{SERVER_PORT}" and state == "LISTENING":
            return int(pid)

    return None


def _read_state() -> dict[str, Any]:
    if not _STATE_FILE.exists():
        return {}

    try:
        return json.loads(_STATE_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _write_state(state: dict[str, Any]) -> None:
    _STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def _clear_stale_state() -> None:
    if _STATE_FILE.exists():
        _STATE_FILE.unlink()


def _state_pid(state: dict[str, Any]) -> int | None:
    pid = state.get("pid")
    return pid if isinstance(pid, int) and pid > 0 else None


def _server_creation_flags() -> int:
    if os.name != "nt":
        return 0

    return (
        subprocess.CREATE_NEW_PROCESS_GROUP
        | subprocess.DETACHED_PROCESS
        | subprocess.CREATE_BREAKAWAY_FROM_JOB
    )


def _is_process_running(pid: int) -> bool:
    if os.name == "nt":
        return _find_windows_listener_pid() == pid

    try:
        os.kill(pid, 0)
    except OSError:
        return False

    return True


def _terminate_process(pid: int) -> None:
    if os.name == "nt":
        subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-Command",
                f"Stop-Process -Id {pid} -Force",
            ],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return

    os.kill(pid, 15)


def _is_server_responding() -> bool:
    try:
        with urllib.request.urlopen(SERVER_URL, timeout=0.5):
            return True
    except (OSError, urllib.error.URLError):
        return False


def _wait_until_ready() -> None:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if _is_server_responding():
            return
        time.sleep(0.1)

    raise RuntimeError(f"Static server did not become ready at {SERVER_URL}.")
