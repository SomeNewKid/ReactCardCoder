"""Command-line interface for the application."""

from __future__ import annotations

import asyncio
import sys

from . import agent, tools


def main(argv: list[str] | None = None) -> int:
    """Run the command-line interface."""
    prompt = _get_prompt(argv)
    if not prompt:
        raise SystemExit(
            "Usage: python -m react_card_coder "
            "start|stop|screenshot|agent|evaluate|repair"
        )
    if prompt == "start":
        print(tools.start_static_server())
        return 0
    if prompt == "stop":
        print(tools.stop_static_server())
        return 0
    if prompt == "screenshot":
        print(tools.capture_screenshots())
        return 0
    if prompt == "agent":
        print(asyncio.run(agent.describe_website_screenshots()))
        return 0
    if prompt == "evaluate":
        print(asyncio.run(agent.evaluate_website_screenshots()))
        return 0
    if prompt == "repair":
        print(asyncio.run(agent.repair_website_script()))
        return 0

    print("Hello from React Card Coder.")
    return 0


def _get_prompt(argv: list[str] | None = None) -> str:
    args = sys.argv[1:] if argv is None else argv
    if not args:
        return ""

    return args[0]
