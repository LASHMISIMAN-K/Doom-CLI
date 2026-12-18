# Doom CLI

A terminal-first AI coding assistant inspired by Antigravity CLI, supporting both **online (Gemini)** and **offline (Ollama)** modes.

![Doom CLI Terminal Mockup](design-mockup.jpg)

## Features

- **Online & Offline Modes:** Switch seamlessly between Google Gemini (`gemini-2.5-flash`) and local Ollama (`qwen2.5:3b`) via `.env` or `/mode`.
- **Tool-Calling Agent Loop:** Reads files, writes/edits code with unified diff previews, searches the workspace, and runs shell commands with `[y/n]` confirmation.
- **Antigravity-Style TUI:** Clean startup banner, horizontal-rule input box, Markdown rendering, and slash commands.

## Installation

```powershell
git clone https://github.com/<your-username>/doom-cli.git
cd doom-cli
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
```

## Configuration

Create or edit `.env` in your workspace:

```env
# Switch between "online" (Gemini) and "offline" (Ollama)
DOOM_MODE=online

# Cloud Provider (Gemini - online)
GEMINI_API_KEY=your-api-key-here

# Local Model (Ollama - offline)
# DOOM_MODEL=qwen2.5:3b
# OLLAMA_BASE_URL=http://localhost:11434
```

## Usage

```powershell
# Interactive mode (prompts to choose Online or Offline on startup)
doom

# Or start directly in a specific mode
doom --mode online
doom --mode offline
```

### Slash Commands

| Command | Description |
| :--- | :--- |
| `/help` | Show available commands |
| `/mode [online\|offline]` | Switch between Gemini and Ollama (interactive if no arg) |
| `/model <name>` | Switch the active LLM model |
| `/plan <task>` | Create a step-by-step plan before making changes |
| `/propose <idea>` | Propose a new change with design, specs, and tasks |
| `/explore <topic>` | Explore ideas and codebase without editing |
| `/apply <change>` | Implement tasks for a proposed change |
| `/archive <change>` | Finalize and archive a completed change |
| `/review` | Review current `git diff` / workspace changes |
| `/fix <issue>` | Diagnose and fix an error or failing test |
| `/compact` | Compact older conversation history |
| `/clear` | Reset conversation history |
| `/status` | Show current mode, model, and workspace |
| `/init` | Create a `DOOM.md` project instructions file |
| `/exit` / `/quit` / `/bye` | Exit Doom CLI |

## Documentation

- [instruction.md](instruction.md) — Build & setup instructions
- [design.md](design.md) — Product & UX design
- [architecture.md](architecture.md) — Technical architecture
