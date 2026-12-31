"""Command line entry point: uv run exitrisk --help."""

import typer

from exitrisk.ingest.coverage import coverage
from exitrisk.ingest.download import download
from exitrisk.ingest.profile import profile
from exitrisk.reporting.jumps import jumps
from exitrisk.reporting.quality import panel
from exitrisk.reporting.word import word

app = typer.Typer(no_args_is_help=True, help="Small-Cap Exit Risk: data tools.")
app.command()(download)
app.command()(coverage)
app.command()(profile)
app.command()(panel)
app.command()(jumps)
app.command()(word)


if __name__ == "__main__":
    app()
