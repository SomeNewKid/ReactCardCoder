"""Claude Agent SDK orchestration for React Card Coder."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    create_sdk_mcp_server,
    query,
    tool,
)

from .tools import capture_screenshots_async, read_script_file, write_script_file

VERBOSE_LOGGING = False

_EVALUATION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "passed": {"type": "boolean"},
        "summary": {"type": "string"},
        "front_image_visible": {"type": "boolean"},
        "back_image_visible_on_hover": {"type": "boolean"},
        "rotation_or_flip_implied": {"type": "boolean"},
        "no_broken_images": {"type": "boolean"},
        "no_obvious_layout_failure": {"type": "boolean"},
        "front_description": {"type": "string"},
        "hover_description": {"type": "string"},
        "issues": {"type": "array", "items": {"type": "string"}},
        "fix_instructions": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "passed",
        "summary",
        "front_image_visible",
        "back_image_visible_on_hover",
        "rotation_or_flip_implied",
        "no_broken_images",
        "no_obvious_layout_failure",
        "front_description",
        "hover_description",
        "issues",
        "fix_instructions",
    ],
}

_REPAIR_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "passed": {"type": "boolean"},
        "attempts": {"type": "integer"},
        "summary": {"type": "string"},
        "changed_script": {"type": "boolean"},
        "front_screenshot_description": {"type": "string"},
        "hover_screenshot_description": {"type": "string"},
        "remaining_issues": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "passed",
        "attempts",
        "summary",
        "changed_script",
        "front_screenshot_description",
        "hover_screenshot_description",
        "remaining_issues",
    ],
}


async def describe_website_screenshots() -> str:
    """Ask Claude to capture and describe the website screenshots."""
    options = ClaudeAgentOptions(
        mcp_servers={"react_card_coder": _agent_tools_server()},
        allowed_tools=["mcp__react_card_coder__capture_screenshots"],
        tools=[],
        system_prompt=(
            "You are a careful visual reviewer for a local web generation tool. "
            "Use only the provided capture_screenshots tool. Describe what is visible "
            "in the default screenshot and in the hover screenshot. Do not edit files."
        ),
    )

    result: str | None = None
    async for message in query(
        prompt=(
            "Capture the local website screenshots, inspect both images, and describe "
            "the default state and hover state separately."
        ),
        options=options,
    ):
        if isinstance(message, ResultMessage) and message.subtype == "success":
            if message.result is None:
                raise RuntimeError("Claude Agent SDK returned an empty result.")
            result = message.result

    if result is None:
        raise RuntimeError(
            "Claude Agent SDK query completed without a successful result."
        )

    return result


async def evaluate_website_screenshots() -> str:
    """Ask Claude to evaluate the website screenshots against the card rubric."""
    options = ClaudeAgentOptions(
        mcp_servers={"react_card_coder": _agent_tools_server()},
        allowed_tools=["mcp__react_card_coder__capture_screenshots"],
        tools=[],
        system_prompt=(
            "You are a strict visual evaluator for a local web generation tool. "
            "Use only the provided capture_screenshots tool. Evaluate the default "
            "and hover screenshots against the requested rotating-card behavior. "
            "Do not edit files."
        ),
        output_format={"type": "json_schema", "schema": _EVALUATION_SCHEMA},
    )

    structured_output: Any | None = None
    async for message in query(
        prompt=(
            "Capture the local website screenshots and evaluate them using this "
            "rubric: "
            "the front image must be visible before hover; the back image must be "
            "visible after hover; the page/CSS should imply a rotation or card-flip "
            "interaction; images must not be broken; and there must be no obvious "
            "layout failure. Return concise fix instructions if any criterion fails."
        ),
        options=options,
    ):
        if isinstance(message, ResultMessage) and message.subtype == "success":
            structured_output = message.structured_output

    if structured_output is None:
        raise RuntimeError(
            "Claude Agent SDK query completed without structured output."
        )

    return json.dumps(structured_output, indent=2)


async def repair_website_script() -> str:
    """Ask Claude to repair the website script and verify with screenshots."""
    options = ClaudeAgentOptions(
        mcp_servers={"react_card_coder": _agent_tools_server()},
        allowed_tools=[
            "mcp__react_card_coder__read_script_file",
            "mcp__react_card_coder__write_script_file",
            "mcp__react_card_coder__capture_screenshots",
        ],
        tools=[],
        system_prompt=(
            "You are a constrained frontend repair agent. You may only inspect and "
            "modify the website JavaScript through the provided read_script_file "
            "and write_script_file tools. Do not ask for broad filesystem access. "
            "The website is served as static files and has no build step, so write "
            "plain browser JavaScript using React.createElement, not JSX. Use the "
            "capture_screenshots tool to verify your work. Stop early if the "
            "screenshots prove the behavior works, and use at most three screenshot "
            "attempts."
        ),
        output_format={"type": "json_schema", "schema": _REPAIR_SCHEMA},
    )

    structured_output: Any | None = None
    model_names: set[str] = set()
    async for message in query(
        prompt=(
            "Repair website/script.js so the React app displays a card whose front "
            "face is /card-front.jpg by default and whose back face is /card-back.jpg "
            "after mouse-over. The transition should be an animated 3D turn around "
            'the vertical axis. Keep a hover target with id="card" so Playwright '
            "can hover it and screenshot it. Read the current script, write the "
            "complete updated script, capture screenshots, inspect them, and revise "
            "if needed within the three-attempt limit."
        ),
        options=options,
    ):
        if isinstance(message, AssistantMessage):
            model_names.add(message.model)
        if isinstance(message, ResultMessage) and message.subtype == "success":
            structured_output = message.structured_output
            _collect_model_usage_names(message.model_usage, model_names)

    if structured_output is None:
        raise RuntimeError(
            "Claude Agent SDK repair query completed without structured output."
        )

    if VERBOSE_LOGGING:
        _print_model_names(model_names)

    return json.dumps(structured_output, indent=2)


def _agent_tools_server() -> Any:
    return create_sdk_mcp_server(
        name="react_card_coder",
        version="0.1.0",
        tools=[
            _capture_screenshots_tool,
            _read_script_file_tool,
            _write_script_file_tool,
        ],
    )


@tool(
    "capture_screenshots",
    "Capture default and hover screenshots of the local website card.",
    {"type": "object", "properties": {}, "additionalProperties": False},
)
async def _capture_screenshots_tool(args: dict[str, Any]) -> dict[str, Any]:
    _ = args
    result = await capture_screenshots_async()
    front_path = Path("screenshots/card-front.jpg").resolve()
    hover_path = Path("screenshots/card-hover.jpg").resolve()

    return {
        "content": [
            {"type": "text", "text": result},
            _image_block(front_path),
            _image_block(hover_path),
        ]
    }


@tool(
    "read_script_file",
    "Read the website script.js file.",
    {"type": "object", "properties": {}, "additionalProperties": False},
)
async def _read_script_file_tool(args: dict[str, Any]) -> dict[str, Any]:
    _ = args
    return {"content": [{"type": "text", "text": read_script_file()}]}


@tool(
    "write_script_file",
    "Overwrite the website script.js file.",
    {
        "type": "object",
        "properties": {"content": {"type": "string"}},
        "required": ["content"],
        "additionalProperties": False,
    },
)
async def _write_script_file_tool(args: dict[str, Any]) -> dict[str, Any]:
    content = args.get("content")
    if not isinstance(content, str):
        raise RuntimeError("write_script_file requires a string content argument.")

    return {"content": [{"type": "text", "text": write_script_file(content)}]}


def _image_block(path: Path) -> dict[str, str]:
    return {
        "type": "image",
        "data": base64.b64encode(path.read_bytes()).decode("ascii"),
        "mimeType": "image/jpeg",
    }


def _collect_model_usage_names(
    model_usage: dict[str, Any] | None,
    model_names: set[str],
) -> None:
    if model_usage is None:
        return

    for key in model_usage:
        if isinstance(key, str) and key:
            model_names.add(key)


def _print_model_names(model_names: set[str]) -> None:
    if not model_names:
        print("Models used by repair agent: unknown")
        return

    print("Models used by repair agent:")
    for model_name in sorted(model_names):
        print(f"- {model_name}")
