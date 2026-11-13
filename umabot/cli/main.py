"""The `umabot` command line (typer)."""

from __future__ import annotations

import typer

import umabot

app = typer.Typer(no_args_is_help=True, add_completion=False, help="Umabot: Umamusume Career bot (Steam).")


@app.callback()
def main() -> None:
    """Umabot: Umamusume Career bot (Steam)."""


@app.command()
def version() -> None:
    """Print the bot's version."""
    typer.echo(f"umabot {umabot.__version__}")
