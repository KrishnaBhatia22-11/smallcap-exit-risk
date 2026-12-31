"""Say which commit made an output, and which commit was used for the first real run."""

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

CODE = ["src", "config", "pyproject.toml", "uv.lock"]


class UncommittedCodeError(RuntimeError):
    """The method must be in Git before it touches real data."""


def git(*words: str) -> str:
    """Run a Git command and return its text."""
    done = subprocess.run(["git", *words], capture_output=True, text=True, check=True)
    return done.stdout.strip()


def committed_version() -> str:
    """The commit of the current code. It refuses to go on if the code is not committed."""
    changed = git("status", "--porcelain", "--", *CODE)
    if changed:
        raise UncommittedCodeError(f"commit the method before a real run:\n{changed}")
    return git("rev-parse", "HEAD")


def first_run(path: Path, commit: str, version: str) -> dict[str, str]:
    """Remember commit and time of the first real run of each rules version, and return this one."""
    runs: dict[str, dict[str, str]] = {}
    if path.exists():
        runs = json.loads(path.read_text(encoding="utf-8"))
    if version not in runs:
        now = datetime.now(UTC).isoformat(timespec="seconds")
        runs[version] = {"commit": commit, "started_utc": now}
        path.write_text(json.dumps(runs, indent=2) + "\n", encoding="utf-8", newline="\n")
    return runs[version]
