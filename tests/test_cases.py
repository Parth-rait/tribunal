from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tribunal.cases import (
    CaseError,
    UnknownCaseError,
    available_cases,
    case_dir,
    load_case_sheet,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_cases_fixed_list_contains_the_course_case() -> None:
    """Cases: the fixed list of available cases contains the course case."""
    cases = available_cases()
    assert "TRB-JS-001" in cases
    assert len(set(cases)) == len(cases)


def test_cases_loads_the_course_case_sheet() -> None:
    """Cases: the sheet of a case on the list is loaded and checked."""
    sheet = load_case_sheet("TRB-JS-001", REPO_ROOT / "cases")
    assert sheet.case_id == "TRB-JS-001"
    assert len(sheet.agreed_facts) == 8
    assert sheet.allowed_verdicts == ["JUSTIFIED", "NOT JUSTIFIED"]


def test_in_2_unknown_case_id_is_refused() -> None:
    """IN-2: a case ID not on the list is refused."""
    with pytest.raises(UnknownCaseError) as exc:
        load_case_sheet("TRB-JS-999", REPO_ROOT / "cases")
    assert "TRB-JS-999" in str(exc.value)


def test_in_2_unknown_case_id_is_refused_even_if_a_directory_matches(
    tmp_path: Path, sheet_data: dict[str, Any]
) -> None:
    """IN-2: only IDs on the fixed list are accepted, not arbitrary directories."""
    outside = tmp_path / "outside"
    outside.mkdir()
    sheet_data["case_id"] = "outside"
    (outside / "charge_sheet.json").write_text(
        json.dumps(sheet_data), encoding="utf-8"
    )
    with pytest.raises(UnknownCaseError):
        load_case_sheet("outside", tmp_path)


def test_sec_5_case_id_is_never_part_of_a_path(
    tmp_path: Path, sheet_data: dict[str, Any]
) -> None:
    """SEC-5: a visitor's case ID never becomes a file path."""
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "charge_sheet.json").write_text(
        json.dumps(sheet_data), encoding="utf-8"
    )
    for bad_id in ("../outside", "outside/../outside", str(outside), "TRB-JS-001/../outside"):
        with pytest.raises(UnknownCaseError):
            load_case_sheet(bad_id, tmp_path)
        with pytest.raises(UnknownCaseError):
            case_dir(bad_id, tmp_path)


def test_cases_case_dir_uses_the_fixed_directory(tmp_path: Path) -> None:
    """Cases: a known case uses its fixed directory, not the caller's text."""
    assert case_dir("TRB-JS-001", tmp_path) == tmp_path / "TRB-JS-001"


def test_cases_sheet_case_id_must_match_the_request(
    tmp_path: Path, sheet_data: dict[str, Any]
) -> None:
    """Cases: a sheet whose case_id differs from the requested case is refused."""
    case_path = tmp_path / "TRB-JS-001"
    case_path.mkdir()
    sheet_data["case_id"] = "TRB-JS-999"
    (case_path / "charge_sheet.json").write_text(
        json.dumps(sheet_data), encoding="utf-8"
    )
    with pytest.raises(CaseError) as exc:
        load_case_sheet("TRB-JS-001", tmp_path)
    assert "TRB-JS-999" in str(exc.value)
