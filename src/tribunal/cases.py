"""The fixed list of available cases and loading their charge sheets."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .contracts import ChargeSheet, parse_charge_sheet

SHEET_FILENAME = "charge_sheet.json"


class CaseError(ValueError):
    """A case cannot be loaded or is not on the list."""


class UnknownCaseError(CaseError):
    """The case ID is not on the fixed list."""


@dataclass(frozen=True)
class CaseEntry:
    case_id: str
    directory: str


CASES: tuple[CaseEntry, ...] = (
    CaseEntry(case_id="TRB-JS-001", directory="TRB-JS-001"),
)


def available_cases() -> tuple[str, ...]:
    return tuple(entry.case_id for entry in CASES)


def _find_case(case_id: str) -> CaseEntry:
    for entry in CASES:
        if entry.case_id == case_id:
            return entry
    raise UnknownCaseError(f"unknown case ID: {case_id!r}")


def case_dir(case_id: str, cases_root: Path) -> Path:
    """Return the fixed directory of a known case. The case ID is never a path part."""
    entry = _find_case(case_id)
    return cases_root / entry.directory


def load_case_sheet(case_id: str, cases_root: Path) -> ChargeSheet:
    """Load and check the sheet for a case on the fixed list."""
    entry = _find_case(case_id)
    path = cases_root / entry.directory / SHEET_FILENAME
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise CaseError(
            f"cannot read the sheet for case {entry.case_id}: {exc}"
        ) from exc
    sheet = parse_charge_sheet(raw)
    if sheet.case_id != entry.case_id:
        raise CaseError(
            f"sheet case_id {sheet.case_id!r} does not match case {entry.case_id!r}"
        )
    return sheet
