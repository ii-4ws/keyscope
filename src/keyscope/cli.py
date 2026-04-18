"""keyscope CLI — capture and view subcommands."""

from __future__ import annotations

import typer

app = typer.Typer(help="Cross-platform keystroke monitoring framework.")


@app.command()
def capture() -> None:
    """Start keystroke capture."""
    typer.echo("keyscope capture — not yet implemented")


@app.command()
def view() -> None:
    """Decrypt and view captured logs."""
    typer.echo("keyscope view — not yet implemented")
