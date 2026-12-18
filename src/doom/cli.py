"""CLI entrypoint and interactive REPL for Doom CLI."""

from __future__ import annotations

import argparse
from pathlib import Path

from prompt_toolkit import PromptSession
from prompt_toolkit.history import InMemoryHistory

from doom import __version__
from doom.agent import DoomAgent
from doom.config import DoomConfig
from doom.ui import console, print_banner, print_footer, print_input_top


HELP_TEXT = """
[bold]Predefined Commands (Antigravity-style):[/bold]
  /help                  Show this help message
  /mode [online|offline] Switch between Gemini (online) and Ollama (offline)
  /model <name>          Switch the active LLM model
  /plan <task>           Create a step-by-step plan before making changes
  /propose <idea>        Propose a new change with design, specs, and tasks
  /explore <topic>       Explore ideas, architecture, and trade-offs
  /apply <change>        Implement tasks for a proposed change
  /archive <change>      Finalize and archive a completed change
  /review                Review current git diff / workspace changes
  /fix <issue>           Diagnose and fix an error or failing test
  /compact               Compact older conversation history
  /clear                 Reset conversation history
  /status                Show current mode, model, workspace, and message count
  /init                  Create a DOOM.md project instructions file
  /exit | /quit | /bye   Exit Doom CLI
"""


def _select_mode_interactive(config: DoomConfig) -> None:
    """Let the user choose Online or Offline mode on startup without editing .env."""
    console.print("[bold]Select Mode:[/bold]  [cyan]1[/cyan]. Online (Gemini)   [cyan]2[/cyan]. Offline (Ollama)")
    choice = console.input("[dim]Choose [1/2] (Enter for current): [/dim]").strip()
    if choice == "1":
        config.provider = "gemini"
        if not config.model.startswith("gemini"):
            config.model = "gemini-2.5-flash"
    elif choice == "2":
        config.provider = "ollama"
        if config.model.startswith("gemini"):
            config.model = "qwen2.5:3b"


def main() -> None:
    """Entrypoint for the `doom` command."""
    parser = argparse.ArgumentParser(prog="doom", description="Doom CLI - AI coding agent")
    parser.add_argument("--model", help="Override the default LLM model")
    parser.add_argument("--mode", choices=["online", "offline"], help="Start in online or offline mode")
    parser.add_argument("--cwd", type=Path, help="Workspace directory")
    parser.add_argument("--version", action="version", version=f"doom {__version__}")
    args = parser.parse_args()

    config = DoomConfig.load(cwd=args.cwd, model_override=args.model)
    if args.mode == "online":
        config.provider = "gemini"
    elif args.mode == "offline":
        config.provider = "ollama"
        if config.model.startswith("gemini"):
            config.model = "qwen2.5:3b"
    else:
        _select_mode_interactive(config)

    if config.provider == "gemini" and not config.api_key:
        console.print("[bold red]Error:[/bold red] GEMINI_API_KEY is not set (use /mode offline or set it in .env).")
        raise SystemExit(1)

    agent = DoomAgent(config)
    session = PromptSession(history=InMemoryHistory())
    print_banner(config.model, str(config.cwd), config.provider)

    while True:
        print_input_top()
        try:
            user_input = session.prompt("").strip()
        except (KeyboardInterrupt, EOFError):
            console.print("\n[dim]Goodbye.[/dim]")
            break
        print_footer()

        if not user_input:
            continue

        if user_input.startswith("/"):
            parts = user_input.split(maxsplit=1)
            cmd = parts[0].lower()
            arg = parts[1].strip() if len(parts) > 1 else ""

            if cmd in ("/exit", "/quit", "/bye"):
                break
            elif cmd == "/help":
                console.print(HELP_TEXT)
            elif cmd == "/clear":
                agent.messages.clear()
                console.print("[dim]Conversation cleared.[/dim]")
            elif cmd == "/status":
                console.print(
                    f"Mode: [cyan]{config.provider}[/cyan] | Model: [cyan]{config.model}[/cyan] | Workspace: {config.cwd} | Messages: {len(agent.messages)}"
                )
            elif cmd == "/mode":
                mode = arg.lower()
                if not mode:
                    _select_mode_interactive(config)
                    agent.provider = agent._build_provider()
                    console.print(f"[dim]Active mode:[/dim] [cyan]{config.provider}[/cyan] ([cyan]{config.model}[/cyan])")
                elif mode in ("online", "offline"):
                    if mode == "online" and not config.api_key:
                        console.print("[bold red]Error:[/bold red] GEMINI_API_KEY is not set.")
                    else:
                        agent.switch_mode(mode)
                        console.print(f"[dim]Switched to[/dim] [cyan]{mode}[/cyan] ([cyan]{config.model}[/cyan])")
                else:
                    console.print("[yellow]Usage:[/yellow] /mode [online|offline]")
            elif cmd == "/compact":
                if len(agent.messages) > 4:
                    agent.messages = agent.messages[-4:]
                    console.print("[dim]Compacted conversation to the last 4 messages.[/dim]")
                else:
                    console.print("[dim]Conversation is already compact.[/dim]")
            elif cmd == "/init":
                doom_md = config.cwd / "DOOM.md"
                if doom_md.exists():
                    console.print("[yellow]DOOM.md already exists.[/yellow]")
                else:
                    doom_md.write_text("# Project Instructions for Doom CLI\n\n- Keep changes concise and well-tested.\n", encoding="utf-8")
                    console.print("[green]Created DOOM.md in workspace.[/green]")
            elif cmd == "/plan" and arg:
                agent.run_turn(f"Create a clear step-by-step plan (do not edit files yet) for: {arg}")
            elif cmd == "/propose" and arg:
                agent.run_turn(
                    f"Propose a new change for '{arg}'. Create a concise proposal, design, and task checklist before editing code."
                )
            elif cmd == "/explore" and arg:
                agent.run_turn(
                    f"Explore and investigate '{arg}' in this codebase. Read relevant files and summarize findings without editing."
                )
            elif cmd == "/apply" and arg:
                agent.run_turn(f"Implement the tasks for '{arg}' step by step and verify with tests.")
            elif cmd == "/archive" and arg:
                agent.run_turn(f"Verify all tasks for '{arg}' are complete, summarize the final state, and archive it.")
            elif cmd == "/review":
                agent.run_turn("Run `git diff` using run_command and review the changes for bugs or improvements.")
            elif cmd == "/fix" and arg:
                agent.run_turn(f"Diagnose and fix this issue in the workspace: {arg}")
            elif cmd == "/model" and arg:
                config.model = arg
                agent.provider.model = arg
                console.print(f"[dim]Switched model to[/dim] [cyan]{arg}[/cyan]")
            else:
                console.print(f"[yellow]Unknown command:[/yellow] {cmd} (try /help)")
            continue

        try:
            agent.run_turn(user_input)
        except KeyboardInterrupt:
            console.print("\n[yellow]Interrupted.[/yellow]")
        except Exception as exc:
            console.print(f"[bold red]Error:[/bold red] {exc}")


if __name__ == "__main__":
    main()
