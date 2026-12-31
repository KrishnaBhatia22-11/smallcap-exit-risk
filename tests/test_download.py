"""Downloader tests. They use a fake remote, so they never touch the internet."""

import hashlib
import json
from pathlib import Path

import pytest

from exitrisk.ingest.download import (
    ChecksumError,
    CoverageSettings,
    DataConfig,
    MissingRemoteFileError,
    ProfileSettings,
    RemoteFile,
    RevisionMismatchError,
    download_files,
    load_data_config,
    parse_years,
    wanted_paths,
)

CONFIG = DataConfig(
    repo_id="made/up",
    revision="a" * 40,
    yearly={"prices_adjusted": "prices/nse_{year}.parquet"},
    yearly_raw={"prices_raw": "raw/nse_{year}.parquet"},
    single={"universe": "universe/nse.parquet"},
    profile=ProfileSettings(price_step_ratio=1.5, example_rows=2, weekly_min_weeks=2),
    coverage=CoverageSettings(first_year=2024, last_year=2025, entry_wait_days=1, window_days=[3]),
)


class FakeRemote:
    """Serves files from a dictionary and counts downloads."""

    def __init__(self, files: dict[str, bytes], wrong_checksum: bool = False) -> None:
        self.files = files
        self.wrong_checksum = wrong_checksum
        self.fetched: list[str] = []

    def list_files(self) -> dict[str, RemoteFile]:
        return {
            path: RemoteFile(
                size=len(body),
                sha256="0" * 64 if self.wrong_checksum else hashlib.sha256(body).hexdigest(),
            )
            for path, body in self.files.items()
        }

    def fetch(self, path: str, raw_dir: Path) -> None:
        self.fetched.append(path)
        target = raw_dir / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(self.files[path])


@pytest.fixture
def remote() -> FakeRemote:
    return FakeRemote(
        {
            "prices/nse_2024.parquet": b"prices 2024",
            "prices/nse_2025.parquet": b"prices 2025",
            "raw/nse_2024.parquet": b"raw 2024",
            "universe/nse.parquet": b"universe",
        }
    )


def run(remote: FakeRemote, tmp_path: Path, years: list[int], config: DataConfig = CONFIG) -> None:
    download_files(config, remote, years, tmp_path / "raw", tmp_path / "copy.json")


def test_first_run_downloads_and_writes_both_manifests(remote: FakeRemote, tmp_path: Path) -> None:
    run(remote, tmp_path, [2024])
    assert remote.fetched == ["prices/nse_2024.parquet", "universe/nse.parquet"]
    manifest = json.loads((tmp_path / "raw" / "manifest.json").read_text())
    assert manifest == json.loads((tmp_path / "copy.json").read_text())
    assert manifest["revision"] == CONFIG.revision
    entry = manifest["files"]["universe/nse.parquet"]
    assert entry["sha256"] == hashlib.sha256(b"universe").hexdigest()
    assert entry["size"] == len(b"universe")


def test_unchanged_file_is_not_downloaded_again(remote: FakeRemote, tmp_path: Path) -> None:
    run(remote, tmp_path, [2024])
    before = (tmp_path / "raw" / "manifest.json").read_bytes()
    remote.fetched.clear()
    run(remote, tmp_path, [2024])
    assert remote.fetched == []
    assert (tmp_path / "raw" / "manifest.json").read_bytes() == before


def test_adding_a_year_keeps_the_old_files(remote: FakeRemote, tmp_path: Path) -> None:
    run(remote, tmp_path, [2024])
    remote.fetched.clear()
    run(remote, tmp_path, [2025])
    assert remote.fetched == ["prices/nse_2025.parquet"]
    manifest = json.loads((tmp_path / "raw" / "manifest.json").read_text())
    assert "prices/nse_2024.parquet" in manifest["files"]


def test_damaged_local_file_is_downloaded_again(remote: FakeRemote, tmp_path: Path) -> None:
    run(remote, tmp_path, [2024])
    (tmp_path / "raw" / "universe" / "nse.parquet").write_bytes(b"UNIVERSE")  # same size
    remote.fetched.clear()
    run(remote, tmp_path, [2024])
    assert remote.fetched == ["universe/nse.parquet"]


def test_wrong_checksum_is_detected_and_file_removed(tmp_path: Path) -> None:
    bad = FakeRemote(
        {"prices/nse_2024.parquet": b"x", "universe/nse.parquet": b"y"}, wrong_checksum=True
    )
    with pytest.raises(ChecksumError, match="nse_2024"):
        run(bad, tmp_path, [2024])
    assert not (tmp_path / "raw" / "prices" / "nse_2024.parquet").exists()
    assert not (tmp_path / "raw" / "manifest.json").exists()


def test_different_revision_is_refused(remote: FakeRemote, tmp_path: Path) -> None:
    run(remote, tmp_path, [2024])
    other = CONFIG.model_copy(update={"revision": "b" * 40})
    with pytest.raises(RevisionMismatchError):
        run(remote, tmp_path, [2024], other)


def test_missing_remote_file_is_an_error(remote: FakeRemote) -> None:
    with pytest.raises(MissingRemoteFileError, match="nse_1999"):
        wanted_paths(CONFIG, [1999], include_raw=False, available=remote.list_files())


def test_raw_files_only_when_asked(remote: FakeRemote) -> None:
    listing = remote.list_files()
    assert "raw/nse_2024.parquet" not in wanted_paths(CONFIG, [2024], False, listing)
    assert "raw/nse_2024.parquet" in wanted_paths(CONFIG, [2024], True, listing)


@pytest.mark.parametrize(
    ("text", "years"),
    [("2024", [2024]), ("2022-2024", [2022, 2023, 2024]), ("2024, 2020,2024", [2020, 2024])],
)
def test_parse_years(text: str, years: list[int]) -> None:
    assert parse_years(text) == years


@pytest.mark.parametrize("text", ["", "20x4", "2024-2020"])
def test_parse_years_rejects_nonsense(text: str) -> None:
    with pytest.raises(ValueError):
        parse_years(text)


def test_project_config_pins_a_full_commit() -> None:
    config = load_data_config(Path("config/data.yaml"))
    assert len(config.revision) == 40
