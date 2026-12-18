"""Tool system for Doom CLI: file operations, search, and shell execution."""

from __future__ import annotations

import difflib
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable


@dataclass
class ToolResult:
    """Result returned by executing a tool."""

    ok: bool
    output: str


def _resolve_in_workspace(cwd: Path, raw_path: str) -> Path:
    """Resolve a path and ensure it stays within the workspace boundary."""
    target = (cwd / raw_path).resolve()
    cwd_resolved = cwd.resolve()
    if target != cwd_resolved and cwd_resolved not in target.parents:
        raise ValueError(f"Path '{raw_path}' escapes workspace '{cwd_resolved}'.")
    return target


def read_file(cwd: Path, path: str, start_line: int = 1, end_line: int = 200) -> ToolResult:
    """Read lines from a file inside the workspace."""
    try:
        target = _resolve_in_workspace(cwd, path)
        if not target.is_file():
            return ToolResult(False, f"File not found: {path}")
        lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
        start_idx = max(0, start_line - 1)
        end_idx = min(len(lines), end_line)
        numbered = [f"{i + 1}: {lines[i]}" for i in range(start_idx, end_idx)]
        return ToolResult(True, "\n".join(numbered) if numbered else "(empty)")
    except Exception as exc:
        return ToolResult(False, f"Error reading {path}: {exc}")


def write_file(
    cwd: Path,
    path: str,
    content: str,
    confirm_cb: Callable[[str, str], bool] | None = None,
) -> ToolResult:
    """Create or overwrite a file inside the workspace."""
    try:
        target = _resolve_in_workspace(cwd, path)
        old_text = target.read_text(encoding="utf-8", errors="replace") if target.exists() else ""
        diff = "".join(
            difflib.unified_diff(
                old_text.splitlines(keepends=True),
                content.splitlines(keepends=True),
                fromfile=f"a/{path}",
                tofile=f"b/{path}",
            )
        )
        if confirm_cb and not confirm_cb(f"Write {path}", diff or content):
            return ToolResult(False, "User declined write_file.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return ToolResult(True, f"Wrote {len(content)} bytes to {path}.")
    except Exception as exc:
        return ToolResult(False, f"Error writing {path}: {exc}")


def edit_file(
    cwd: Path,
    path: str,
    target_text: str,
    replacement: str,
    confirm_cb: Callable[[str, str], bool] | None = None,
) -> ToolResult:
    """Replace an exact target substring in a file."""
    try:
        target = _resolve_in_workspace(cwd, path)
        if not target.is_file():
            return ToolResult(False, f"File not found: {path}")
        original = target.read_text(encoding="utf-8", errors="replace")
        if target_text not in original:
            return ToolResult(False, f"Target text not found in {path}.")
        updated = original.replace(target_text, replacement, 1)
        diff = "".join(
            difflib.unified_diff(
                original.splitlines(keepends=True),
                updated.splitlines(keepends=True),
                fromfile=f"a/{path}",
                tofile=f"b/{path}",
            )
        )
        if confirm_cb and not confirm_cb(f"Edit {path}", diff):
            return ToolResult(False, "User declined edit_file.")
        target.write_text(updated, encoding="utf-8")
        return ToolResult(True, f"Updated {path}.")
    except Exception as exc:
        return ToolResult(False, f"Error editing {path}: {exc}")


def run_command(
    cwd: Path,
    command: str,
    confirm_cb: Callable[[str, str], bool] | None = None,
) -> ToolResult:
    """Execute a shell command in the workspace."""
    try:
        if confirm_cb and not confirm_cb("Run command", command):
            return ToolResult(False, "User declined run_command.")
        proc = subprocess.run(
            command,
            cwd=str(cwd),
            shell=True,
            capture_output=True,
            text=True,
            timeout=60,
        )
        output = (proc.stdout or "") + (proc.stderr or "")
        if len(output) > 8000:
            output = output[:8000] + "\n... (truncated)"
        return ToolResult(proc.returncode == 0, f"Exit code: {proc.returncode}\n{output}".strip())
    except Exception as exc:
        return ToolResult(False, f"Error running command: {exc}")


def search(cwd: Path, query: str, path: str = ".") -> ToolResult:
    """Search for text in files within the workspace."""
    try:
        base = _resolve_in_workspace(cwd, path)
        matches: list[str] = []
        for file_path in base.rglob("*"):
            if not file_path.is_file():
                continue
            if any(part.startswith(".") or part in ("node_modules", "__pycache__") for part in file_path.parts):
                continue
            try:
                for idx, line in enumerate(file_path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                    if query in line:
                        rel = file_path.relative_to(cwd)
                        matches.append(f"{rel}:{idx}: {line.strip()}")
                        if len(matches) >= 50:
                            return ToolResult(True, "\n".join(matches) + "\n... (truncated at 50 matches)")
            except OSError:
                continue
        return ToolResult(True, "\n".join(matches) if matches else "No matches found.")
    except Exception as exc:
        return ToolResult(False, f"Error searching: {exc}")


TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "name": "read_file",
        "description": "Read lines from a file in the workspace.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Relative path to the file."},
                "start_line": {"type": "integer", "description": "1-based start line."},
                "end_line": {"type": "integer", "description": "1-based end line."},
            },
            "required": ["path"],
        },
    },
    {
        "name": "write_file",
        "description": "Create or overwrite a file in the workspace.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Relative path to the file."},
                "content": {"type": "string", "description": "Full file content."},
            },
            "required": ["path", "content"],
        },
    },
    {
        "name": "edit_file",
        "description": "Replace an exact target string in an existing file.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Relative path to the file."},
                "target_text": {"type": "string", "description": "Exact text to replace."},
                "replacement": {"type": "string", "description": "Replacement text."},
            },
            "required": ["path", "target_text", "replacement"],
        },
    },
    {
        "name": "run_command",
        "description": "Run a shell command in the workspace.",
        "parameters": {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "Shell command to execute."},
            },
            "required": ["command"],
        },
    },
    {
        "name": "search",
        "description": "Search for a text query across workspace files.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Text to search for."},
                "path": {"type": "string", "description": "Optional relative directory."},
            },
            "required": ["query"],
        },
    },
]
