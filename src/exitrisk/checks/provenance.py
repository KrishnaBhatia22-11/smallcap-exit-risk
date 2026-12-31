"""Say which commit made an output, and which commit was used for the first real run."""

import json
import subprocess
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


def first_run(path: Path, commit: str) -> str:
    """Remember the commit of the first real run for ever, and return it."""
    if not path.exists():
        text = json.dumps({"first_real_run_with_commit": commit}, indent=2)
        path.write_text(text + "\n", encoding="utf-8", newline="\n")
    first: str = json.loads(path.read_text(encoding="utf-8"))["first_real_run_with_commit"]
    return first
