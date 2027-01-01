"""Download a pinned version of the dataset and prove every file arrived intact."""

import hashlib
import json
from collections.abc import Iterable, Mapping
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Annotated, Protocol

import typer
import yaml
from pydantic import BaseModel, ConfigDict, Field

CONFIG_PATH = Path("config/data.yaml")
RAW_DIR = Path("data/raw")
MANIFEST_COPY = Path("reports/data_manifest.json")
MANIFEST_NAME = "manifest.json"


class ChecksumError(RuntimeError):
    """A file does not match the checksum published by the source."""


class MissingRemoteFileError(RuntimeError):
    """A file we need is not in the dataset."""


class RevisionMismatchError(RuntimeError):
    """The local files come from another version of the dataset."""


class ProfileSettings(BaseModel):
    """Settings for the data checks. These are not study definitions."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    price_step_ratio: float = Field(gt=1)
    example_rows: int = Field(gt=0)
    weekly_min_weeks: int = Field(gt=0)


class CoverageSettings(BaseModel):
    """Settings for working out how late a jump can have a full outcome window."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    first_year: int
    last_year: int
    entry_wait_days: int = Field(gt=0)
    window_days: list[int]


class PanelSettings(BaseModel):
    """Settings for building the clean panel. These are not study definitions."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    first_year: int
    last_year: int
    factor_tolerance: float = Field(gt=0, lt=1)
    same_factor: float = Field(gt=0, lt=1)
    short_session_share: float = Field(gt=0, lt=1)
    session_compare_days: int = Field(gt=0)
    largest_breaks: int = Field(gt=0)
    tiny_price: float = Field(gt=0)
    long_gap_days: int = Field(gt=0)
    shared_dates: int = Field(gt=0)
    manual_check_rows: int = Field(gt=0)
    manual_check_seed: int


class GateSettings(BaseModel):
    """How many jumps are enough to go on."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    jumps: int = Field(gt=0)
    stocks: int = Field(gt=0)
    years: int = Field(gt=0)
    jumps_in_a_year: int = Field(gt=0)


class JumpCheckSettings(BaseModel):
    """Settings for checking the jump list. These are not study definitions."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    seed: int
    fake_levels: list[float]
    bunch_width: float = Field(gt=0, lt=1)
    bunch_ring: tuple[float, float]
    beyond_margin: float = Field(gt=0, lt=1)
    strong_luck: float = Field(gt=0, lt=1)
    weak_luck: float = Field(gt=0, lt=1)
    min_group_matches: int = Field(gt=0)
    largest: int = Field(gt=0)
    one_day_share: float = Field(gt=0, lt=1)
    quiet_days: int = Field(gt=0)
    early_days: int = Field(gt=0)
    low_price: float = Field(gt=0)
    examples: int = Field(gt=0)
    busiest_months: int = Field(gt=0)
    frequent_stocks: int = Field(gt=0)
    extreme_days: int = Field(gt=0)
    price_bands: list[float]
    tiny_price: float = Field(gt=0)
    large_adjustment: float = Field(gt=0, lt=1)
    previous_close_gap: float = Field(gt=0, lt=1)
    future_samples: int = Field(gt=0)
    charts: int = Field(gt=0)
    gate: GateSettings
    distrust: dict[str, float]
    guesses: dict[str, tuple[float, float]]
    new_guesses: dict[str, tuple[float, float]]
    last_guesses: dict[str, tuple[float, float]]


class RangeCheckSettings(BaseModel):
    """How to try the 95% ranges on made-up jumps."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    worlds: int = Field(gt=0)
    resamples: int = Field(gt=0)
    quarters: int = Field(gt=1)
    least: float = Field(gt=0, lt=1)


class OutcomeCheckSettings(BaseModel):
    """Settings for the outcome results. These are not study definitions."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    seed: int
    resamples: int = Field(ge=5000)
    tail: float = Field(gt=0, lt=0.5)
    few: int = Field(gt=0)
    swing_factor: float = Field(gt=1)
    swing_min_moves: int = Field(gt=1)
    same_band: float = Field(gt=0, lt=1)
    bad_gap: float = Field(lt=0)
    price_bands: list[float]
    rise_bands: list[float]
    fake_sets: int = Field(gt=0)
    fake_limit: float = Field(gt=0)
    fake_ranges_off: int = Field(ge=0)
    cases_per_kind: int = Field(gt=0)
    second_range_gap: float = Field(gt=0)
    model_cases: dict[str, int]
    range_check: RangeCheckSettings
    old_guesses: dict[str, tuple[float, float]]
    new_guesses: dict[str, tuple[float, float]]


class AddedLaterSettings(BaseModel):
    """Settings for questions that came up after the first results of Phase 4."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    rise_swing_factor: float = Field(gt=1)
    strongest_quarters: int = Field(gt=0)
    fewer_quarters: list[int]


class ReviewCheckSettings(BaseModel):
    """Settings for the checks that two outside reviews asked for."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    narrow_limits: list[float]
    plain_series: str
    trade_to_trade: list[str]
    stuck_lines: list[float]
    fairer_lines: list[float]
    score_lines: list[float]
    covid: tuple[date, date]
    guesses: dict[str, tuple[float, float]]


class RuleSettings(BaseModel):
    """Settings for the simple rule. The reasons are in docs/rule_plan_phase6.md."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    test_years: list[int]
    entry_days: int = Field(gt=0)
    top_share: float = Field(gt=0, lt=1)
    high_share: float = Field(gt=0, lt=1)
    low_share: float = Field(gt=0, lt=1)
    least_in_box: int = Field(gt=0)
    within: float = Field(ge=0, lt=1)
    few: int = Field(gt=0)
    covid: tuple[date, date]
    shuffles: int = Field(gt=0)
    shuffle_range: tuple[float, float]
    second_draws: int = Field(gt=0)
    second_range_gap: float = Field(gt=0)
    guesses: dict[str, tuple[float, float]]


class ModelSettings(BaseModel):
    """Settings for the models. The reasons are in docs/model_plan_phase7.md."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    first_inner_year: int
    least_bad: int = Field(gt=0)
    fallback: int = Field(ge=0)
    cut_tail: float = Field(gt=0, lt=0.5)
    alphas: list[float] = Field(min_length=1, max_length=12)
    leaves: list[int]
    trees: list[int]
    least_in_leaf: list[int]
    tree_params: dict[str, int | float]
    seed: int
    high_from: float = Field(gt=0, lt=1)
    low_under: float = Field(gt=0, lt=1)
    ratio_all: tuple[float, float]
    ratio_year: tuple[float, float]
    slope: tuple[float, float]
    calibration_groups: int = Field(gt=1)
    largest_gap: float = Field(gt=0, lt=1)
    seeds: int = Field(gt=0)
    more_years: list[int]
    more_years_test: list[int]
    improving: float = Field(gt=0, lt=1)
    worst: int = Field(gt=0)
    shuffles: dict[str, int]
    shuffle_range: tuple[float, float]
    workers: int = Field(gt=0)
    sensible: dict[str, tuple[float, float]]
    guesses: dict[str, tuple[float, float]]


class FeatureSettings(BaseModel):
    """Settings for the features of a jump. The reasons are in docs/feature_plan_phase5.md."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    past_days: int = Field(gt=0)
    past_least_days: int = Field(gt=0)
    swing_least_moves: int = Field(gt=1)
    rise_least_moves: int = Field(gt=1)
    earlier_days: int = Field(gt=0)
    longest_listing: int = Field(gt=0)
    start_unknown_before_day: int = Field(gt=0)
    trade_to_trade: list[str]
    near_copy: float = Field(gt=0, lt=1)
    far_out: float = Field(gt=0)
    clear_difference: float = Field(gt=0, lt=1)
    alarm: float = Field(gt=0.5, lt=1)
    alarm_explained: dict[str, str]
    seed: int
    nonsense_days: int = Field(gt=0)
    raw_cut_days: int = Field(gt=0)
    workers: int = Field(gt=0)
    possible: dict[str, tuple[float, float | None]]
    guesses: dict[str, tuple[float, float]]


class DataConfig(BaseModel):
    """Contents of config/data.yaml."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    repo_id: str
    revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    yearly: dict[str, str]
    yearly_raw: dict[str, str]
    single: dict[str, str]
    profile: ProfileSettings
    coverage: CoverageSettings
    panel: PanelSettings
    jumps: JumpCheckSettings
    outcomes: OutcomeCheckSettings
    added_later: AddedLaterSettings
    review_checks: ReviewCheckSettings
    rule: RuleSettings
    model: ModelSettings
    features: FeatureSettings


class RemoteFile(BaseModel):
    """What the source says about one file."""

    size: int
    sha256: str


class FileRecord(BaseModel):
    """One downloaded file, as written in the manifest."""

    size: int
    sha256: str
    downloaded_at: str


class Manifest(BaseModel):
    """The list of everything downloaded, and from which version."""

    repo_id: str
    revision: str
    files: dict[str, FileRecord] = {}


class Remote(Protocol):
    """Anything that can list and fetch files. Tests use a fake one."""

    def list_files(self) -> dict[str, RemoteFile]:
        """Return every file in the pinned version."""
        ...

    def fetch(self, path: str, raw_dir: Path) -> None:
        """Save one file as raw_dir / path."""
        ...


class HuggingFaceRemote:
    """The real dataset on Hugging Face. No account or token is used."""

    def __init__(self, repo_id: str, revision: str) -> None:
        self.repo_id = repo_id
        self.revision = revision

    def list_files(self) -> dict[str, RemoteFile]:
        """List files that have a published SHA-256 (all the parquet files)."""
        from huggingface_hub import HfApi
        from huggingface_hub.hf_api import RepoFile

        tree = HfApi(token=False).list_repo_tree(
            self.repo_id, recursive=True, revision=self.revision, repo_type="dataset"
        )
        return {
            item.path: RemoteFile(size=item.size, sha256=item.lfs.sha256)
            for item in tree
            if isinstance(item, RepoFile) and item.lfs is not None
        }

    def fetch(self, path: str, raw_dir: Path) -> None:
        """Download one file at the pinned version."""
        from huggingface_hub import hf_hub_download

        hf_hub_download(
            self.repo_id,
            path,
            repo_type="dataset",
            revision=self.revision,
            local_dir=raw_dir,
            force_download=True,
            token=False,
        )


def load_data_config(path: Path) -> DataConfig:
    """Read and validate config/data.yaml."""
    return DataConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def parse_years(text: str) -> list[int]:
    """Turn '2024', '2020-2024' or '2020,2024' into a sorted list of years."""
    years: set[int] = set()
    for part in text.split(","):
        first, _, last = part.strip().partition("-")
        start = int(first)
        end = int(last) if last else start
        if end < start:
            raise ValueError(f"The year range {part!r} runs backwards")
        years.update(range(start, end + 1))
    return sorted(years)


def file_sha256(path: Path) -> str:
    """Calculate the SHA-256 checksum of a file."""
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def wanted_paths(
    config: DataConfig, years: Iterable[int], include_raw: bool, available: Mapping[str, RemoteFile]
) -> list[str]:
    """Return the files to download, after checking that each one really exists."""
    templates = [*config.yearly.values(), *(config.yearly_raw.values() if include_raw else [])]
    paths = [template.format(year=year) for year in years for template in templates]
    paths += config.single.values()
    missing = [path for path in paths if path not in available]
    if missing:
        raise MissingRemoteFileError(f"Not in the dataset: {', '.join(missing)}")
    return paths


def load_manifest(raw_dir: Path, config: DataConfig) -> Manifest:
    """Read the existing manifest, or start an empty one."""
    path = raw_dir / MANIFEST_NAME
    if not path.exists():
        return Manifest(repo_id=config.repo_id, revision=config.revision)
    manifest = Manifest.model_validate_json(path.read_text(encoding="utf-8"))
    if (manifest.repo_id, manifest.revision) != (config.repo_id, config.revision):
        raise RevisionMismatchError(
            f"data/raw holds {manifest.repo_id}@{manifest.revision}, but the config asks for "
            f"{config.repo_id}@{config.revision}. Move the old files away first."
        )
    return manifest


def save_manifest(manifest: Manifest, targets: Iterable[Path]) -> None:
    """Write the same manifest to every target path."""
    body = json.dumps(manifest.model_dump(), indent=2, sort_keys=True) + "\n"
    for target in targets:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8", newline="\n")


def is_intact(path: Path, expected: RemoteFile) -> bool:
    """Say whether a local file exists and matches the published size and checksum."""
    return (
        path.exists()
        and path.stat().st_size == expected.size
        and file_sha256(path) == expected.sha256
    )


def download_files(
    config: DataConfig,
    remote: Remote,
    years: Iterable[int],
    raw_dir: Path,
    manifest_copy: Path,
    include_raw: bool = False,
) -> dict[str, bool]:
    """Download what is missing. Returns each path and whether it was downloaded now."""
    manifest = load_manifest(raw_dir, config)
    available = remote.list_files()
    result: dict[str, bool] = {}
    for path in wanted_paths(config, years, include_raw, available):
        expected, local = available[path], raw_dir / path
        if path in manifest.files and is_intact(local, expected):
            result[path] = False
            continue
        remote.fetch(path, raw_dir)
        if not is_intact(local, expected):
            local.unlink(missing_ok=True)
            raise ChecksumError(f"{path} does not match its published checksum; file removed")
        manifest.files[path] = FileRecord(
            size=expected.size,
            sha256=expected.sha256,
            downloaded_at=datetime.now(UTC).isoformat(timespec="seconds"),
        )
        save_manifest(manifest, [raw_dir / MANIFEST_NAME, manifest_copy])
        result[path] = True
    return result


def download(
    years: Annotated[str, typer.Option(help="2024, or 2012-2026, or 2020,2024")],
    raw: Annotated[bool, typer.Option(help="Also download the raw price files")] = False,
) -> None:
    """Download the pinned dataset files into data/raw."""
    config = load_data_config(CONFIG_PATH)
    remote = HuggingFaceRemote(config.repo_id, config.revision)
    result = download_files(config, remote, parse_years(years), RAW_DIR, MANIFEST_COPY, raw)
    for path, is_new in result.items():
        typer.echo(f"{'downloaded' if is_new else 'unchanged '}  {path}")
    typer.echo(f"{sum(result.values())} downloaded, {len(result)} checked")
