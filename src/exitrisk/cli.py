"""Command line entry point: uv run exitrisk --help."""

from pathlib import Path
from typing import Annotated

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


@app.command()
def outcomes(
    data_dir: Annotated[Path, typer.Option(help="Folder with the clean data.")] = Path(
        "data/processed"
    ),
) -> None:
    """Work out what happened after the jumps of train and tune, and write the report."""
    # Loaded only here. The gate of `exitrisk jumps` fails if any outcome code is loaded.
    from exitrisk.reporting.outcomes import run_outcomes

    run_outcomes(data_dir)


@app.command()
def features(
    data_dir: Annotated[Path, typer.Option(help="Folder with the clean data.")] = Path(
        "data/processed"
    ),
    raw_dir: Annotated[Path, typer.Option(help="Folder with the download.")] = Path("data/raw"),
) -> None:
    """Describe every train and tune jump by what was known on its day, and check for leaks."""
    # Loaded only here, for the same reason.
    from exitrisk.reporting.features import run_features

    run_features(data_dir, raw_dir)


@app.command(name="review-checks")
def review_checks(
    data_dir: Annotated[Path, typer.Option(help="Folder with the clean data.")] = Path(
        "data/processed"
    ),
) -> None:
    """Answer the questions of two outside reviews. They came after the results."""
    # Loaded only here, for the same reason.
    from exitrisk.reporting.review_checks import run_review_checks

    run_review_checks(data_dir)


@app.command()
def rule(
    data_dir: Annotated[Path, typer.Option(help="Folder with the clean data.")] = Path(
        "data/processed"
    ),
    fact: Annotated[
        list[str] | None,
        typer.Option(help="Score one new jump, for example --fact raw_price=12.5. Repeat it."),
    ] = None,
    open_tune: Annotated[
        bool, typer.Option("--open-tune", help="The one look at tune. Only after the freeze.")
    ] = False,
) -> None:
    """Judge the simple rules of Phase 6, or score one new jump with the frozen rule."""
    # Loaded only here, for the same reason.
    from exitrisk.reporting.rule import print_score, run_rule

    if fact:
        print_score(fact)
    else:
        run_rule(data_dir, open_tune)


@app.command()
def model(
    data_dir: Annotated[Path, typer.Option(help="Folder with the clean data.")] = Path(
        "data/processed"
    ),
    fact: Annotated[
        list[str] | None,
        typer.Option(help="Score one new jump, for example --fact raw_price=12.5. Repeat it."),
    ] = None,
    open_tune: Annotated[
        bool, typer.Option("--open-tune", help="The one look at tune. Only after the freeze.")
    ] = False,
) -> None:
    """Compare machine learning with the share price, or score one new jump."""
    # Loaded only here, for the same reason.
    from exitrisk.reporting.model import print_model_score, run_model

    if fact:
        print_model_score(fact)
    else:
        run_model(data_dir, open_tune)


if __name__ == "__main__":
    app()
