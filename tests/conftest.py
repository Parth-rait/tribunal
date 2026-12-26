from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def sheet_data() -> dict[str, Any]:
    return {
        "case_id": "TRB-JS-001",
        "source": "A source",
        "defendant": "Jon Snow",
        "deceased": "Daenerys Targaryen",
        "what_happened": "Jon killed Daenerys.",
        "question": "Was it justified?",
        "allowed_verdicts": ["JUSTIFIED", "NOT JUSTIFIED"],
        "type_of_judgment": "Moral and political.",
        "agreed_facts": ["Fact one.", "Fact two."],
        "open_questions": ["Question one?"],
        "note_to_judges": "Decide this.",
        "evidence_rules": ["Rule one."],
        "excluded_evidence": "Leave out the novels.",
    }


@pytest.fixture
def evidence_numbers() -> tuple[str, ...]:
    return tuple(f"F{i}" for i in range(1, 9))


@pytest.fixture
def advocate_data() -> dict[str, Any]:
    return {
        "position": "Jon was justified.",
        "points": [
            {"claim": "one", "evidence": ["F1"], "kind": "fact", "assumption": None},
            {"claim": "two", "evidence": ["F2"], "kind": "inference", "assumption": None},
            {"claim": "three", "evidence": ["F3"], "kind": "fact", "assumption": None},
        ],
        "strongest_point_against": {"point": "against", "answer": "reply"},
        "doubt": "a doubt",
        "closing": "short closing",
    }


@pytest.fixture
def judge_data() -> dict[str, Any]:
    return {
        "main_principle": "A principle.",
        "reasons": [
            {"reason": "r1", "evidence": ["F1"], "kind": "fact", "assumption": None},
            {"reason": "r2", "evidence": ["F2"], "kind": "inference", "assumption": None},
        ],
        "strongest_objection": {"objection": "o", "answer": "a"},
        "doubt": "d",
        "verdict": "NOT JUSTIFIED",
    }
