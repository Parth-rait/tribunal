"""Load versions.toml: which model plays which role, and the shared call settings."""

from __future__ import annotations

import math
import re
import tomllib
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path
from typing import Any

CALL_FIELDS = (
    "temperature",
    "max_output_tokens",
    "timeout_seconds",
    "attempts",
    "response_format",
    "reasoning_effort",
    "require_parameters",
)

REASONING_EFFORTS = ("low", "medium", "high")

_VARIANT_SUFFIX = re.compile(r":.*$")
_DATE_SUFFIXES = (
    re.compile(r"[-_:@]?\d{4}-\d{2}-\d{2}$"),
    re.compile(r"[-_:@]?\d{8}$"),
)


class VersionsError(ValueError):
    """The versions setup is broken."""


@dataclass(frozen=True)
class CallSettings:
    temperature: float
    max_output_tokens: int
    timeout_seconds: int
    attempts: int
    response_format: str
    reasoning_effort: str
    require_parameters: bool


@dataclass(frozen=True)
class ResolvedVersion:
    number: int
    label: str
    role_models: dict[str, str]
    call_settings: CallSettings


@dataclass(frozen=True)
class _VersionDefinition:
    number: int
    label: str
    role_models: dict[str, str]


def canonical_model_key(model: str) -> str:
    """Return the lowercase model name without a variant suffix or date."""
    key = model.strip().lower()
    while True:
        changed = _VARIANT_SUFFIX.sub("", key)
        for pattern in _DATE_SUFFIXES:
            changed = pattern.sub("", changed)
        if changed == key:
            return key
        key = changed


def _check_model_name(model: Any, label: str) -> str:
    if not isinstance(model, str) or not model.strip():
        raise VersionsError(f"{label} needs a non-blank model")
    if model != model.strip():
        raise VersionsError(f"{label} model name must not have spaces around it")
    if model.lower().startswith("openrouter/"):
        raise VersionsError(
            f"{label} model {model!r} is an automatic router; name one model"
        )
    return model


def _is_int(value: Any) -> bool:
    return type(value) is int


def _parse_call_settings(data: dict[str, Any]) -> CallSettings:
    call = data.get("call")
    if not isinstance(call, dict):
        raise VersionsError("versions file has no [call] table")
    unknown = set(call) - set(CALL_FIELDS)
    if unknown:
        raise VersionsError(f"unknown call setting(s): {', '.join(sorted(unknown))}")
    missing = [field for field in CALL_FIELDS if field not in call]
    if missing:
        raise VersionsError(f"call setting missing: {', '.join(missing)}")

    temperature = call["temperature"]
    if type(temperature) not in (int, float):
        raise VersionsError("call setting temperature must be a number")
    if not math.isfinite(temperature):
        raise VersionsError("call setting temperature must be finite")
    if not 0 <= temperature <= 2:
        raise VersionsError("call setting temperature must be from 0 to 2")
    for field in ("max_output_tokens", "timeout_seconds"):
        if not _is_int(call[field]):
            raise VersionsError(f"call setting {field} must be an integer")
        if call[field] <= 0:
            raise VersionsError(f"call setting {field} must be above 0")
    if not _is_int(call["attempts"]):
        raise VersionsError("call setting attempts must be an integer")
    if call["attempts"] != 2:
        raise VersionsError("call setting attempts must be 2")
    response_format = call["response_format"]
    if not isinstance(response_format, str) or not response_format.strip():
        raise VersionsError("call setting response_format must be non-blank text")
    reasoning_effort = call["reasoning_effort"]
    if not isinstance(reasoning_effort, str) or reasoning_effort not in REASONING_EFFORTS:
        raise VersionsError(
            "call setting reasoning_effort must be low, medium or high"
        )
    require_parameters = call["require_parameters"]
    if type(require_parameters) is not bool:
        raise VersionsError("call setting require_parameters must be true or false")

    return CallSettings(
        temperature=float(temperature),
        max_output_tokens=call["max_output_tokens"],
        timeout_seconds=call["timeout_seconds"],
        attempts=call["attempts"],
        response_format=response_format,
        reasoning_effort=reasoning_effort,
        require_parameters=require_parameters,
    )


def _label(table: dict[str, Any], number: int) -> str:
    label = table.get("label")
    if not isinstance(label, str) or not label.strip():
        raise VersionsError(f"version {number} needs a non-blank label")
    return label


def _parse_version_one(table: dict[str, Any], role_order: tuple[str, ...]) -> _VersionDefinition:
    if "models" in table:
        raise VersionsError("version 1 must not name models per role")
    unknown = set(table) - {"label", "all_roles"}
    if unknown:
        raise VersionsError(
            f"version 1 has unknown field(s): {', '.join(sorted(unknown))}"
        )
    label = _label(table, 1)
    model = _check_model_name(table.get("all_roles"), "version 1 all_roles")
    return _VersionDefinition(
        number=1,
        label=label,
        role_models={role: model for role in role_order},
    )


def _parse_version_two(table: dict[str, Any], role_order: tuple[str, ...]) -> _VersionDefinition:
    if "all_roles" in table:
        raise VersionsError("version 2 must not use one all_roles model")
    unknown = set(table) - {"label", "models"}
    if unknown:
        raise VersionsError(
            f"version 2 has unknown field(s): {', '.join(sorted(unknown))}"
        )
    label = _label(table, 2)
    models = table.get("models")
    if not isinstance(models, dict):
        raise VersionsError("version 2 needs a [versions.2.models] table")

    known_roles = set(role_order)
    unknown_roles = sorted(set(models) - known_roles)
    if unknown_roles:
        raise VersionsError(
            f"version 2 names unknown role(s): {', '.join(unknown_roles)}"
        )
    missing_roles = [role for role in role_order if role not in models]
    if missing_roles:
        raise VersionsError(
            f"version 2 is missing role(s): {', '.join(missing_roles)}"
        )

    role_models: dict[str, str] = {}
    canonical_owner: dict[str, str] = {}
    for role in role_order:
        model = _check_model_name(models[role], f"version 2 role '{role}'")
        key = canonical_model_key(model)
        if key in canonical_owner:
            other = canonical_owner[key]
            raise VersionsError(
                f"version 2 gives the same model to '{other}' and '{role}'"
            )
        canonical_owner[key] = role
        role_models[role] = model
    return _VersionDefinition(number=2, label=label, role_models=role_models)


class Versions:
    def __init__(
        self,
        call_settings: CallSettings,
        definitions: dict[int, _VersionDefinition],
    ) -> None:
        self._call_settings = call_settings
        self._definitions = definitions

    @property
    def call_settings(self) -> CallSettings:
        return self._call_settings

    def resolve(self, number: int) -> ResolvedVersion:
        definition = self._definitions.get(number)
        if definition is None:
            raise VersionsError(f"unknown version: {number!r}")
        return ResolvedVersion(
            number=definition.number,
            label=definition.label,
            role_models=dict(definition.role_models),
            call_settings=self._call_settings,
        )


def load_versions(path: Path, role_ids: Collection[str]) -> Versions:
    """Load versions.toml, refusing broken version 1 or version 2 setups."""
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise VersionsError(f"cannot read versions file {path}: {exc}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise VersionsError(f"versions file {path} is not valid TOML: {exc}") from exc

    if not isinstance(data, dict):
        raise VersionsError("versions file must be a TOML table")
    unknown_top = set(data) - {"call", "versions"}
    if unknown_top:
        raise VersionsError(
            f"unknown section(s) in versions file: {', '.join(sorted(unknown_top))}"
        )
    call_settings = _parse_call_settings(data)

    role_order = tuple(role_ids)
    if not role_order:
        raise VersionsError("no roles given")
    if not all(isinstance(role, str) and role.strip() for role in role_order):
        raise VersionsError("role names must be non-blank text")
    if len(set(role_order)) != len(role_order):
        raise VersionsError("a role is listed more than once")

    versions_raw = data.get("versions")
    if not isinstance(versions_raw, dict):
        raise VersionsError("versions file has no [versions] table")
    unknown_versions = set(versions_raw) - {"1", "2"}
    if unknown_versions:
        raise VersionsError(
            f"unknown version(s): {', '.join(sorted(unknown_versions))}"
        )
    if "1" not in versions_raw or not isinstance(versions_raw["1"], dict):
        raise VersionsError("versions file has no [versions.1] table")
    if "2" not in versions_raw or not isinstance(versions_raw["2"], dict):
        raise VersionsError("versions file has no [versions.2] table")

    definitions = {
        1: _parse_version_one(versions_raw["1"], role_order),
        2: _parse_version_two(versions_raw["2"], role_order),
    }
    return Versions(call_settings=call_settings, definitions=definitions)
