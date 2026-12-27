"""Read OPENROUTER_API_KEY and load all configuration when the app starts."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from .cases import CASES, CaseError, case_dir, load_case_sheet
from .contracts import ChargeSheet
from .evidence import Event, EvidenceError, load_events
from .prompts import Prompts, PromptsError, load_prompts
from .roles import Roles, RolesError, load_roles
from .versions import Versions, VersionsError, load_versions

REPO_ROOT = Path(__file__).resolve().parents[2]


class SettingsError(ValueError):
    """The app cannot start because a setting or config file is missing or broken."""


@dataclass(frozen=True)
class LoadedCase:
    case_id: str
    sheet: ChargeSheet
    events: tuple[Event, ...]


@dataclass(frozen=True)
class Settings:
    api_key: str = field(repr=False)
    root: Path
    roles: Roles
    versions: Versions
    prompts: Prompts
    cases: tuple[LoadedCase, ...]

    def __repr__(self) -> str:
        return (
            f"Settings(api_key=<redacted>, root={self.root!r}, "
            f"roles={self.roles!r}, versions={self.versions!r}, "
            f"prompts={self.prompts!r}, cases={self.cases!r})"
        )

    def __str__(self) -> str:
        return self.__repr__()

    def case(self, case_id: str) -> LoadedCase:
        for item in self.cases:
            if item.case_id == case_id:
                return item
        raise SettingsError(f"unknown case ID: {case_id!r}")


def _settings_error(exc: Exception) -> SettingsError:
    return SettingsError(str(exc))


def load_settings(
    root: Path | str | None = None,
    env: Mapping[str, str] | None = None,
) -> Settings:
    """Check the environment and load roles, versions, prompts, evidence and cases."""
    root_path = REPO_ROOT if root is None else Path(root)
    environment = os.environ if env is None else env

    raw_key = environment.get("OPENROUTER_API_KEY")
    if not isinstance(raw_key, str) or not raw_key.strip():
        raise SettingsError("OPENROUTER_API_KEY is missing or blank")
    api_key = raw_key.strip()

    prompts_dir = root_path / "prompts"
    try:
        prompts = load_prompts(prompts_dir)
    except PromptsError as exc:
        raise _settings_error(exc) from exc

    if not CASES:
        raise SettingsError("no cases are defined")
    cases_root = root_path / "cases"
    evidence_root = root_path / "evidence"

    loaded_cases: list[LoadedCase] = []
    for entry in CASES:
        try:
            sheet = load_case_sheet(entry.case_id, cases_root)
        except CaseError as exc:
            raise _settings_error(exc) from exc
        evidence_path = evidence_root / f"{entry.case_id}.toml"
        try:
            events = load_events(evidence_path)
        except EvidenceError as exc:
            raise _settings_error(exc) from exc
        loaded_cases.append(
            LoadedCase(case_id=entry.case_id, sheet=sheet, events=events)
        )

    first_case = CASES[0]
    try:
        roles = load_roles(
            root_path / "config" / "roles.toml",
            case_dir(first_case.case_id, cases_root),
        )
    except (RolesError, CaseError) as exc:
        raise _settings_error(exc) from exc

    try:
        versions = load_versions(
            root_path / "config" / "versions.toml",
            roles.role_ids,
        )
    except VersionsError as exc:
        raise _settings_error(exc) from exc

    return Settings(
        api_key=api_key,
        root=root_path,
        roles=roles,
        versions=versions,
        prompts=prompts,
        cases=tuple(loaded_cases),
    )
