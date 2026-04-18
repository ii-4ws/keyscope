"""keyscope CLI — capture and view subcommands."""

from __future__ import annotations

import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from keyscope.config import Config
from keyscope.models import ClipboardEvent, KeyEvent
from keyscope.viewer import ViewStats

app = typer.Typer(
    help="Cross-platform keystroke monitoring framework.",
    no_args_is_help=True,
)
console = Console()


@app.command()
def capture(
    backend: str = typer.Option("auto", help="Capture backend: auto, evdev, win32, pynput."),
    config: Optional[str] = typer.Option(None, help="Path to YAML config file."),
    output_dir: str = typer.Option("./keyscope_logs", help="Directory for encrypted log files."),
    passphrase: Optional[str] = typer.Option(None, help="Encryption passphrase (prompted if omitted)."),
    no_clipboard: bool = typer.Option(False, help="Disable clipboard monitoring."),
) -> None:
    """Start keystroke capture."""
    cfg = Config.load(config)
    cfg.output_dir = output_dir
    if no_clipboard:
        cfg.clipboard_enabled = False
    if backend != "auto":
        cfg.backend = backend

    if not passphrase:
        passphrase = typer.prompt("Passphrase", hide_input=True)

    logging.basicConfig(
        level=getattr(logging, cfg.log_level, logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    if cfg.backend in ("evdev",) and os.geteuid() != 0:
        console.print(
            "[yellow]Warning:[/yellow] evdev backend requires root. "
            "Run with sudo or use --backend pynput."
        )

    from keyscope.monitor import Monitor

    monitor = Monitor(cfg, passphrase, backend_override=backend if backend != "auto" else None)
    console.print(
        f"[green]keyscope[/green] monitoring started "
        f"(backend={monitor.backend_name}, output={cfg.output_dir})"
    )
    console.print("[dim]Press Ctrl+C to stop.[/dim]")

    total = monitor.run_until_interrupted()
    console.print(f"\n[green]Done.[/green] {total} events captured.")


@app.command()
def view(
    log_file: Optional[str] = typer.Option(None, help="Path to a single .enc log file."),
    log_dir: Optional[str] = typer.Option(None, help="Directory containing .enc log files."),
    passphrase: Optional[str] = typer.Option(None, help="Decryption passphrase (prompted if omitted)."),
    filter_window: Optional[str] = typer.Option(None, help="Filter by window title (substring)."),
    filter_after: Optional[str] = typer.Option(None, help="Show events after this ISO timestamp."),
    filter_before: Optional[str] = typer.Option(None, help="Show events before this ISO timestamp."),
    stats: bool = typer.Option(False, help="Show session statistics."),
    export_json: Optional[str] = typer.Option(None, help="Export filtered events to JSON file."),
) -> None:
    """Decrypt and view captured logs."""
    from keyscope.viewer import compute_stats, export_json as do_export, filter_events, load_events

    paths: list[Path] = []
    if log_file:
        paths.append(Path(log_file))
    elif log_dir:
        paths.extend(sorted(Path(log_dir).glob("*.enc")))
    else:
        default = Path("./keyscope_logs")
        if default.exists():
            paths.extend(sorted(default.glob("*.enc")))

    if not paths:
        console.print("[red]No log files found.[/red]")
        raise typer.Exit(1)

    if not passphrase:
        passphrase = typer.prompt("Passphrase", hide_input=True)

    events = load_events(paths, passphrase)

    after_dt = datetime.fromisoformat(filter_after) if filter_after else None
    before_dt = datetime.fromisoformat(filter_before) if filter_before else None

    filtered = filter_events(
        events,
        window_filter=filter_window,
        after=after_dt,
        before=before_dt,
    )

    if stats:
        _print_stats(compute_stats(filtered))
    elif export_json:
        do_export(filtered, Path(export_json))
        console.print(f"[green]Exported {len(filtered)} events to {export_json}[/green]")
    else:
        _print_events(filtered)


def _print_events(events: list[KeyEvent | ClipboardEvent | object]) -> None:
    table = Table(show_header=True)
    table.add_column("Time", style="dim", width=25)
    table.add_column("Type", width=10)
    table.add_column("Key/Content", width=20)
    table.add_column("Modifiers", width=15)
    table.add_column("Window", width=30)

    for ev in events:
        if isinstance(ev, KeyEvent):
            table.add_row(
                ev.timestamp[:19],
                "[cyan]key[/cyan]",
                ev.key,
                " ".join(ev.modifiers) if ev.modifiers else "",
                ev.window_title[:30] if ev.window_title else "",
            )
        elif isinstance(ev, ClipboardEvent):
            table.add_row(
                ev.timestamp[:19],
                "[yellow]clipboard[/yellow]",
                ev.content_preview[:20] + "..." if len(ev.content_preview) > 20 else ev.content_preview,
                "",
                "",
            )

    console.print(table)
    console.print(f"[dim]{len(events)} events total[/dim]")


def _print_stats(s: ViewStats) -> None:
    console.print("\n[bold]Session Statistics[/bold]\n")
    console.print(f"  Keystrokes:       {s.total_keystrokes}")
    console.print(f"  Clipboard events: {s.total_clipboard_events}")
    console.print(f"  Duration:         {s.session_duration_seconds:.0f}s")
    console.print(f"  Keys/min:         {s.keys_per_minute:.1f}")

    if s.top_windows:
        console.print("\n  [bold]Top Windows:[/bold]")
        for window, count in s.top_windows:
            console.print(f"    {count:>5}  {window}")
