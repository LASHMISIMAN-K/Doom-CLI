"""Terminal UI helpers for Doom CLI using Rich."""

from __future__ import annotations

from pathlib import Path

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.rule import Rule
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text

from doom import __version__

console = Console()

_ASSETS_IMAGE = Path(__file__).parent / "assets" / "doom.jpg"


def _render_image_halfblocks(image_path: Path, width: int = 26, height: int = 18) -> Text | None:
    """Render an image as 24-bit RGB half-block (▀) terminal art."""
    try:
        from PIL import Image
    except ImportError:
        return None

    if not image_path.is_file():
        return None

    img = Image.open(image_path).convert("RGB").resize((width, height), Image.Resampling.LANCZOS)
    pixels = img.load()
    art = Text()
    for y in range(0, height - 1, 2):
        for x in range(width):
            r1, g1, b1 = pixels[x, y]
            r2, g2, b2 = pixels[x, y + 1]
            art.append("▀", style=f"rgb({r1},{g1},{b1}) on rgb({r2},{g2},{b2})")
        if y + 2 < height:
            art.append("\n")
    return art


def _render_image_sixel(image_path: Path) -> str | None:
    """Render an exact Sixel image if `chafa` is installed."""
    import shutil
    import subprocess

    if not image_path.is_file() or not shutil.which("chafa"):
        return None
    try:
        proc = subprocess.run(
            ["chafa", "--format=sixels", "--size=40x20", str(image_path)],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout
    except Exception:
        pass
    return None


def print_banner(model: str, cwd: str, provider: str = "gemini") -> None:
    """Print the Antigravity-style startup banner with crisp pixel-art Doctor Doom face."""
    mode_label = "offline (ollama)" if provider == "ollama" else "online (gemini)"
    info = (
        f"[bold #2ecc71]Doom CLI {__version__}[/]\n"
        f"[dim]{mode_label} · {model}[/]\n"
        f"[dim]{cwd.replace(chr(92), '/')}[/]"
    )

    logo: Text | str | None = _render_image_halfblocks(_ASSETS_IMAGE)
    if logo is None:
        logo = (
            "[bold #58d68d]███████▄[/]\n"
            "[bold #2ecc71]██    ██[/]\n"
            "[bold #27ae60]██    ██[/]\n"
            "[bold #1e8449]██    ██[/]\n"
            "[bold #145a32]███████▀[/]"
        )
    grid = Table.grid(padding=(0, 3))
    grid.add_column()
    grid.add_column(vertical="middle")
    grid.add_row(logo, info)
    console.print()
    console.print(grid)
    console.print()


def print_input_top() -> None:
    """Print the top divider of the Antigravity-style input box."""
    console.print(Rule(style="dim"))


def print_footer() -> None:
    """Print the bottom divider and shortcut hint."""
    console.print(Rule(style="dim"))
    console.print("[dim]for shortcuts (/help, /mode online|offline)[/]")


def print_markdown(text: str) -> None:
    """Render Markdown response to the terminal."""
    if text.strip():
        console.print(Markdown(text))


def print_tool_call(name: str, args: dict) -> None:
    """Display a tool invocation banner."""
    summary = ", ".join(f"{k}={repr(v)[:60]}" for k, v in args.items())
    console.print(f"[bold yellow]> Running[/bold yellow] [cyan]{name}[/cyan]({summary})")


def confirm_action(title: str, detail: str) -> bool:
    """Prompt the user for [y/n] confirmation with a preview."""
    console.print(Panel(Syntax(detail, "diff", theme="monokai", word_wrap=True), title=title, border_style="yellow"))
    answer = console.input("[bold yellow]Allow this action? [y/N]: [/bold yellow]").strip().lower()
    return answer in ("y", "yes")
