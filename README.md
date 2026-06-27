# React Card Coder

React Card Coder is a small Python command-line sample for exploring visual
feedback with Anthropic's Claude Agent SDK. It gives a constrained local agent a
tiny React webpage to edit, captures browser screenshots with Playwright, and
uses vision feedback to decide whether the webpage behaves correctly.

> [!WARNING]
> This is an experimental project and should not be considered production-ready.

The project was created to test whether an agent can use screenshots as a
feedback loop while repairing a local frontend file. The editable website is
intentionally small: a static HTML page, a React script, and front/back card
images. The agent is not given broad filesystem access. Instead, it uses narrow
tools for reading and writing `website/script.js`, plus a screenshot tool for
visual verification.

## What It Does

The sample website presents a card with a front image by default. On mouse-over,
the card performs a simple 3D rotation around its vertical axis and reveals the
back image.

The agent workflow can:

- start a local static server for `website`
- capture the default and hover states with Playwright
- pass compact screenshots to Claude as image inputs
- evaluate the screenshots against a card-flip rubric
- repair `website/script.js` through narrow read/write tools
- stop the local server after each run

The repair loop is deliberately bounded and focused. It exists to demonstrate
visual feedback, not to implement a general-purpose coding agent.

## Requirements

- Python 3.11.
- PowerShell on Windows.
- An `ANTHROPIC_API_KEY` environment variable for Claude model calls.
- Playwright browser binaries for Chromium.
- Network access when loading the sample React UMD scripts from `unpkg.com`.

## Setup

Create the virtual environment and install the project with development
dependencies:

```powershell
.\scripts\setup-dev.ps1
```

The setup script expects Python 3.11 at the path configured in
`scripts\setup-dev.ps1`.

If Playwright has not installed Chromium yet, install the browser runtime:

```powershell
.\.venv\Scripts\python.exe -m playwright install chromium
```

## Running

Run commands from the repository root.

Start and stop the static website server:

```powershell
.\.venv\Scripts\python.exe -m react_card_coder start
.\.venv\Scripts\python.exe -m react_card_coder stop
```

Capture the default and hover screenshots:

```powershell
.\.venv\Scripts\python.exe -m react_card_coder screenshot
```

Describe the screenshots with Claude:

```powershell
.\.venv\Scripts\python.exe -m react_card_coder agent
```

Evaluate the screenshots against the card-flip rubric and print structured JSON:

```powershell
.\.venv\Scripts\python.exe -m react_card_coder evaluate
```

Run the constrained repair agent:

```powershell
.\.venv\Scripts\python.exe -m react_card_coder repair
```

The repair command may update `website/script.js`, capture screenshots, and stop
early once the visual evaluation passes.

## Development Checks

Run formatting, linting, type checking, and tests:

```powershell
.\scripts\check.ps1
```

This runs:

- `ruff format .`
- `ruff check .`
- `pyright`
- `pytest`

## Project Structure

```text
src/react_card_coder/
  __main__.py     Package entry point for python -m react_card_coder
  cli.py          Command-line entry point
  agent.py        Claude Agent SDK orchestration and structured evaluation
  tools.py        Narrow tools for server control, screenshots, and script edits
  screenshots.py  Playwright screenshot capture

website/
  index.html      Static page that hosts the React app
  script.js       Editable React app script
  card-front.jpg  Front face image
  card-back.jpg   Back face image

screenshots/
  card-front.jpg  Last captured default-state screenshot
  card-hover.jpg  Last captured hover-state screenshot

tests/
  test_smoke.py

scripts/
  setup-dev.ps1
  check.ps1
```

## Notes

The website is served with Python's static file server, for example:

```powershell
python -m http.server 5173 --directory website
```

The screenshot tooling starts and stops that server automatically for normal CLI
runs. Images in the website use root-relative paths such as `/card-front.jpg`,
so the page should be viewed through the local server rather than opened
directly from disk.

The agent's write access is intentionally narrow. The repair workflow exposes a
tool to read `website/script.js`, a tool to overwrite `website/script.js`, and a
tool to capture screenshots. It does not expose a general file editor.

Claude behavior and final wording can vary between runs because the repair,
description, and evaluation steps are model-driven. Anthropic API calls may
incur usage costs.

## Third-Party Notices

This project has direct runtime dependencies on third-party Python packages,
including `claude-agent-sdk` and `playwright`. The sample webpage also loads
React and ReactDOM from `unpkg.com`. See each package's license metadata for
full license and notice terms.

## License

GNU General Public License v3.0. See the `LICENSE` file for details.
