from __future__ import annotations

from itertools import pairwise
from pathlib import Path

import pytest

from tribunal.roles import RolesError, load_roles

REPO_ROOT = Path(__file__).resolve().parents[1]

VALID_ROLES = """
[advocates.jon-snow]
name = "Jon Snow"
side = "defence"
profile = "advocates/jon-snow.md"

[advocates.tyrion-lannister]
name = "Tyrion Lannister"
side = "defence"
profile = "advocates/tyrion-lannister.md"

[advocates.daenerys-targaryen]
name = "Daenerys Targaryen"
side = "prosecution"
profile = "advocates/daenerys-targaryen.md"

[advocates.grey-worm]
name = "Grey Worm"
side = "prosecution"
profile = "advocates/grey-worm.md"

[judges.judge-a]
name = "Judge A"
profile = "judges/judge-a.md"

[judges.judge-b]
name = "Judge B"
profile = "judges/judge-b.md"

[judges.judge-c]
name = "Judge C"
profile = "judges/judge-c.md"
"""

VALID_PROFILES = {
    "advocates/jon-snow.md": "Jon Snow profile.",
    "advocates/tyrion-lannister.md": "Tyrion Lannister profile.",
    "advocates/daenerys-targaryen.md": "Daenerys Targaryen profile.",
    "advocates/grey-worm.md": "Grey Worm profile.",
    "judges/judge-a.md": "Judge A profile.",
    "judges/judge-b.md": "Judge B profile.",
    "judges/judge-c.md": "Judge C profile.",
}


def write_setup(
    tmp_path: Path,
    roles_toml: str,
    profiles: dict[str, str],
) -> tuple[Path, Path]:
    case_dir = tmp_path / "case"
    for relative, text in profiles.items():
        path = case_dir / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    config_path = tmp_path / "roles.toml"
    config_path.write_text(roles_toml, encoding="utf-8")
    return config_path, case_dir


def test_roles_actual_config_loads_2_defence_2_prosecution_and_3_judges() -> None:
    """Roles: the real config has exactly 2 defence, 2 prosecution and 3 judges."""
    roles = load_roles(
        REPO_ROOT / "config" / "roles.toml",
        REPO_ROOT / "cases" / "TRB-JS-001",
    )
    assert sum(a.side == "defence" for a in roles.advocates) == 2
    assert sum(a.side == "prosecution" for a in roles.advocates) == 2
    assert len(roles.judges) == 3
    assert len(roles.role_ids) == 7
    assert len(set(roles.role_ids)) == 7


def test_iso_5_advocates_are_in_alternating_order() -> None:
    """ISO-5: the advocates' order alternates between the sides."""
    roles = load_roles(
        REPO_ROOT / "config" / "roles.toml",
        REPO_ROOT / "cases" / "TRB-JS-001",
    )
    sides = [advocate.side for advocate in roles.advocates]
    assert sides == ["defence", "prosecution", "defence", "prosecution"]
    for left, right in pairwise(sides):
        assert left != right


def test_roles_profiles_are_loaded() -> None:
    """Roles: each profile is read from the case directory."""
    roles = load_roles(
        REPO_ROOT / "config" / "roles.toml",
        REPO_ROOT / "cases" / "TRB-JS-001",
    )
    for advocate in roles.advocates:
        assert advocate.profile.strip()
        assert advocate.name.strip()
    for judge in roles.judges:
        assert judge.profile.strip()
        assert judge.name.strip()


def test_roles_empty_profile_is_refused(tmp_path: Path) -> None:
    """Roles: a setup with an empty profile is refused."""
    profiles = dict(VALID_PROFILES)
    profiles["judges/judge-b.md"] = "   \n"
    config_path, case_dir = write_setup(tmp_path, VALID_ROLES, profiles)
    with pytest.raises(RolesError) as exc:
        load_roles(config_path, case_dir)
    assert "empty" in str(exc.value)
    assert "judge-b" in str(exc.value)


def test_roles_missing_profile_is_refused(tmp_path: Path) -> None:
    """Roles: a missing profile file is refused."""
    profiles = dict(VALID_PROFILES)
    del profiles["advocates/grey-worm.md"]
    config_path, case_dir = write_setup(tmp_path, VALID_ROLES, profiles)
    with pytest.raises(RolesError) as exc:
        load_roles(config_path, case_dir)
    assert "grey-worm" in str(exc.value)


def test_roles_wrong_defence_count_is_refused(tmp_path: Path) -> None:
    """Roles: a setup without exactly 2 defence advocates is refused."""
    roles_toml = VALID_ROLES.replace(
        'side = "defence"\nprofile = "advocates/tyrion-lannister.md"',
        'side = "prosecution"\nprofile = "advocates/tyrion-lannister.md"',
    )
    config_path, case_dir = write_setup(tmp_path, roles_toml, VALID_PROFILES)
    with pytest.raises(RolesError) as exc:
        load_roles(config_path, case_dir)
    assert "defence" in str(exc.value)
    assert "1 defence" in str(exc.value)
    assert "3 prosecution" in str(exc.value)


def test_roles_wrong_prosecution_count_is_refused(tmp_path: Path) -> None:
    """Roles: a setup without exactly 2 prosecution advocates is refused."""
    roles_toml = VALID_ROLES.replace(
        'side = "prosecution"\nprofile = "advocates/grey-worm.md"',
        'side = "defence"\nprofile = "advocates/grey-worm.md"',
    )
    config_path, case_dir = write_setup(tmp_path, roles_toml, VALID_PROFILES)
    with pytest.raises(RolesError) as exc:
        load_roles(config_path, case_dir)
    assert "prosecution" in str(exc.value)
    assert "3 defence" in str(exc.value)
    assert "1 prosecution" in str(exc.value)


def test_roles_wrong_judge_count_is_refused(tmp_path: Path) -> None:
    """Roles: a setup without exactly 3 judges is refused."""
    roles_toml = VALID_ROLES.split("[judges.judge-c]")[0]
    profiles = {
        key: value for key, value in VALID_PROFILES.items() if "judge-c" not in key
    }
    config_path, case_dir = write_setup(tmp_path, roles_toml, profiles)
    with pytest.raises(RolesError) as exc:
        load_roles(config_path, case_dir)
    assert "judges" in str(exc.value)
