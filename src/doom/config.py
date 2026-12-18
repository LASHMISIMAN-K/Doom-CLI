"""Configuration and workspace settings for Doom CLI."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path


DEFAULT_CONFIG_PATH = Path.home() / ".doom" / "config.json"


@dataclass
class DoomConfig:
    """Runtime configuration for Doom CLI."""

    provider: str = "gemini"
    model: str = "gemini-2.5-flash"
    api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"
    cwd: Path = Path.cwd()
    auto_approve_reads: bool = True
    confirm_writes: bool = True
    confirm_commands: bool = True
    max_tool_turns: int = 15

    @classmethod
    def load(cls, cwd: Path | None = None, model_override: str | None = None) -> "DoomConfig":
        """Load configuration from ~/.doom/config.json, .env, and environment variables."""
        resolved_cwd = (cwd or Path.cwd()).resolve()
        env_file = resolved_cwd / ".env"
        if env_file.is_file():
            for line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k and v and k not in os.environ:
                    os.environ[k] = v

        data: dict = {}
        if DEFAULT_CONFIG_PATH.exists():
            try:
                data = json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                data = {}

        mode = os.environ.get("DOOM_MODE", "").strip().lower()
        provider = os.environ.get("DOOM_PROVIDER") or data.get("provider", "gemini")
        if mode == "offline":
            provider = "ollama"
        elif mode == "online":
            provider = "gemini"

        default_model = "qwen2.5:3b" if provider == "ollama" else "gemini-2.5-flash"
        api_key = os.environ.get("GEMINI_API_KEY") or data.get("api_key", "")
        model = model_override or os.environ.get("DOOM_MODEL") or data.get("model", default_model)
        ollama_base_url = os.environ.get("OLLAMA_BASE_URL") or data.get("ollama_base_url", "http://localhost:11434")

        return cls(
            provider=provider,
            model=model,
            api_key=api_key,
            ollama_base_url=ollama_base_url,
            cwd=resolved_cwd,
            auto_approve_reads=data.get("auto_approve_reads", True),
            confirm_writes=data.get("confirm_writes", True),
            confirm_commands=data.get("confirm_commands", True),
            max_tool_turns=data.get("max_tool_turns", 15),
        )

    def load_project_instructions(self) -> str:
        """Load DOOM.md or AGENTS.md from the workspace if present."""
        for filename in ("DOOM.md", "AGENTS.md"):
            path = self.cwd / filename
            if path.is_file():
                try:
                    return path.read_text(encoding="utf-8")
                except OSError:
                    pass
        return ""
