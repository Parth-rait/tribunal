"""Load the roles and their profiles."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SIDES = ("defence", "prosecution")
DEFENCE_ADVOCATES = 2
PROSECUTION_ADVOCATES = 2
JUDGE_COUNT = 3


class RolesError(ValueError):
    """The roles setup is broken."""


@dataclass(frozen=True)
class Advocate:
    id: str
    name: str
    side: str
    profile: str


@dataclass(frozen=True)
class Judge:
    id: str
    name: str
    profile: str


@dataclass(frozen=True)
class Roles:
    advocates: tuple[Advocate, ...]
    judges: tuple[Judge, ...]

    @property
    def role_ids(self) -> tuple[str, ...]:
        return tuple(a.id for a in self.advocates) + tuple(j.id for j in self.judges)


def _read_profile(case_dir: Path, role_id: str, relative: Any, kind: str) -> str:
    if not isinstance(relative, str) or not relative.strip():
        raise RolesError(f"{kind} '{role_id}' has no profile path")
    path = case_dir / relative
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise RolesError(
            f"profile for {kind} '{role_id}' cannot be read at {path}: {exc}"
        ) from exc
    if not text.strip():
        raise RolesError(f"profile for {kind} '{role_id}' is empty")
    return text


def _read_entry_text(entry: dict[str, Any], field: str, label: str) -> str:
    value = entry.get(field)
    if not isinstance(value, str) or not value.strip():
        raise RolesError(f"{label} has no {field}")
    return value


def _check_extra_fields(entry: dict[str, Any], allowed: set[str], label: str) -> None:
    extra = set(entry) - allowed
    if extra:
        raise RolesError(f"{label} has unknown field(s): {', '.join(sorted(extra))}")


def _alternate(advocates: list[Advocate]) -> tuple[Advocate, ...]:
    defence = [a for a in advocates if a.side == "defence"]
    prosecution = [a for a in advocates if a.side == "prosecution"]
    if advocates[0].side == "defence":
        first, second = defence, prosecution
    else:
        first, second = prosecution, defence
    return tuple(item for pair in zip(first, second, strict=True) for item in pair)


def load_roles(config_path: Path, case_dir: Path) -> Roles:
    """Load roles.toml and each role's profile, refusing a broken setup."""
    try:
        data = tomllib.loads(config_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise RolesError(f"cannot read roles file {config_path}: {exc}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise RolesError(f"roles file {config_path} is not valid TOML: {exc}") from exc

    unknown_tables = set(data) - {"advocates", "judges"}
    if unknown_tables:
        raise RolesError(
            f"unknown section(s) in roles file: {', '.join(sorted(unknown_tables))}"
        )

    advocates_raw = data.get("advocates")
    if not isinstance(advocates_raw, dict):
        raise RolesError("roles file has no [advocates] table")
    judges_raw = data.get("judges")
    if not isinstance(judges_raw, dict):
        raise RolesError("roles file has no [judges] table")

    advocates: list[Advocate] = []
    for role_id, entry in advocates_raw.items():
        if not role_id.strip():
            raise RolesError("advocate has a blank id")
        if not isinstance(entry, dict):
            raise RolesError(f"advocate '{role_id}' must be a table")
        _check_extra_fields(entry, {"name", "side", "profile"}, f"advocate '{role_id}'")
        name = _read_entry_text(entry, "name", f"advocate '{role_id}'")
        side = entry.get("side")
        if side not in SIDES:
            raise RolesError(f"advocate '{role_id}' has invalid side {side!r}")
        profile = _read_profile(case_dir, role_id, entry.get("profile"), "advocate")
        advocates.append(Advocate(role_id, name, side, profile))

    judges: list[Judge] = []
    for role_id, entry in judges_raw.items():
        if not role_id.strip():
            raise RolesError("judge has a blank id")
        if not isinstance(entry, dict):
            raise RolesError(f"judge '{role_id}' must be a table")
        _check_extra_fields(entry, {"name", "profile"}, f"judge '{role_id}'")
        name = _read_entry_text(entry, "name", f"judge '{role_id}'")
        profile = _read_profile(case_dir, role_id, entry.get("profile"), "judge")
        judges.append(Judge(role_id, name, profile))

    defence_count = sum(1 for a in advocates if a.side == "defence")
    prosecution_count = sum(1 for a in advocates if a.side == "prosecution")
    if defence_count != DEFENCE_ADVOCATES:
        raise RolesError(
            f"need exactly {DEFENCE_ADVOCATES} defence advocates, found {defence_count}"
        )
    if prosecution_count != PROSECUTION_ADVOCATES:
        raise RolesError(
            "need exactly "
            f"{PROSECUTION_ADVOCATES} prosecution advocates, found {prosecution_count}"
        )
    if len(judges) != JUDGE_COUNT:
        raise RolesError(f"need exactly {JUDGE_COUNT} judges, found {len(judges)}")

    role_ids = [a.id for a in advocates] + [j.id for j in judges]
    if len(role_ids) != len(set(role_ids)):
        raise RolesError("the same role id is used more than once")

    return Roles(advocates=_alternate(advocates), judges=tuple(judges))
