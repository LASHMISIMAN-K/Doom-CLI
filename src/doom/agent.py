"""Core ReAct / tool-calling agent loop for Doom CLI."""

from __future__ import annotations

from typing import Any

from doom.config import DoomConfig
from doom.llm import GeminiProvider, OllamaProvider
from doom.tools import (
    TOOL_SCHEMAS,
    ToolResult,
    edit_file,
    read_file,
    run_command,
    search,
    write_file,
)
from doom.ui import confirm_action, print_markdown, print_tool_call


class DoomAgent:
    """Manages conversation history, tool dispatch, and the agent loop."""

    def __init__(self, config: DoomConfig) -> None:
        self.config = config
        self.messages: list[dict[str, Any]] = []
        self.provider = self._build_provider()

    def _build_provider(self) -> GeminiProvider | OllamaProvider:
        if self.config.provider == "ollama":
            return OllamaProvider(base_url=self.config.ollama_base_url, model=self.config.model)
        return GeminiProvider(api_key=self.config.api_key, model=self.config.model)

    def switch_mode(self, mode: str) -> None:
        """Switch between 'online' (Gemini) and 'offline' (Ollama)."""
        if mode == "offline":
            self.config.provider = "ollama"
            if self.config.model.startswith("gemini"):
                self.config.model = "qwen2.5:3b"
        elif mode == "online":
            self.config.provider = "gemini"
            if not self.config.model.startswith("gemini"):
                self.config.model = "gemini-2.5-flash"
        self.provider = self._build_provider()

    def system_prompt(self) -> str:
        """Build the system prompt including workspace instructions."""
        base = (
            f"You are Doom, an AI coding assistant in a terminal.\n"
            f"Current workspace: {self.config.cwd}\n"
            "Use the provided tools to inspect files, search code, edit files, and run commands. "
            "Be concise and accurate."
        )
        extra = self.config.load_project_instructions()
        if extra:
            base += f"\n\nProject instructions:\n{extra}"
        return base

    def _execute_tool(self, name: str, args: dict[str, Any]) -> ToolResult:
        """Dispatch a tool call to its implementation."""
        print_tool_call(name, args)
        write_cb = confirm_action if self.config.confirm_writes else None
        cmd_cb = confirm_action if self.config.confirm_commands else None

        if name == "read_file":
            return read_file(
                self.config.cwd,
                args["path"],
                int(args.get("start_line", 1)),
                int(args.get("end_line", 200)),
            )
        if name == "write_file":
            return write_file(self.config.cwd, args["path"], args["content"], confirm_cb=write_cb)
        if name == "edit_file":
            return edit_file(
                self.config.cwd,
                args["path"],
                args["target_text"],
                args["replacement"],
                confirm_cb=write_cb,
            )
        if name == "run_command":
            return run_command(self.config.cwd, args["command"], confirm_cb=cmd_cb)
        if name == "search":
            return search(self.config.cwd, args["query"], args.get("path", "."))
        return ToolResult(False, f"Unknown tool: {name}")

    def run_turn(self, user_input: str) -> None:
        """Run one user turn through the tool-calling loop."""
        self.messages.append({"role": "user", "text": user_input})

        for _ in range(self.config.max_tool_turns):
            resp = self.provider.generate(self.system_prompt(), self.messages, TOOL_SCHEMAS)

            if resp.text:
                print_markdown(resp.text)

            self.messages.append(
                {"role": "assistant", "text": resp.text, "tool_calls": resp.tool_calls}
            )

            if not resp.tool_calls:
                return

            for tc in resp.tool_calls:
                result = self._execute_tool(tc.name, tc.args)
                self.messages.append(
                    {"role": "tool", "name": tc.name, "content": result.output}
                )
