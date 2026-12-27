from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from tribunal.settings import REPO_ROOT, SettingsError, load_settings

KEY = "test-key-123"
ENV = {"OPENROUTER_API_KEY": KEY}


def copy_tree(tmp_path: Path) -> Path:
    for name in ("config", "prompts", "evidence", "cases"):
        shutil.copytree(REPO_ROOT / name, tmp_path / name)
    return tmp_path


def test_settings_loads_key_roles_versions_prompts_evidence_and_cases() -> None:
    """Settings: the real repository loads every part and hides the key."""
    settings = load_settings(root=REPO_ROOT, env=ENV)
    assert settings.api_key == KEY
    assert len(settings.roles.role_ids) == 7
    assert set(settings.versions.resolve(1).role_models) == set(
        settings.roles.role_ids
    )
    assert len(set(settings.versions.resolve(2).role_models.values())) == 7
    assert settings.prompts.rules.strip()
    assert settings.prompts.advocate.strip()
    assert settings.prompts.judge.strip()
    assert [case.case_id for case in settings.cases] == ["TRB-JS-001"]
    loaded = settings.case("TRB-JS-001")
    assert loaded.sheet.case_id == "TRB-JS-001"
    assert len(loaded.sheet.agreed_facts) == 8
    assert all(event.approved is True for event in loaded.events)
    assert KEY not in repr(settings)
    assert KEY not in str(settings)


def test_settings_missing_or_blank_key_is_refused_and_named() -> None:
    """Settings: a missing or blank OPENROUTER_API_KEY stops the app."""
    for env in ({}, {"OPENROUTER_API_KEY": ""}, {"OPENROUTER_API_KEY": "   "}):
        with pytest.raises(SettingsError) as exc:
            load_settings(root=REPO_ROOT, env=env)
        assert "OPENROUTER_API_KEY" in str(exc.value)


def test_settings_uses_os_environ_when_env_is_not_given(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Settings: by default it reads OPENROUTER_API_KEY from the process env."""
    monkeypatch.setenv("OPENROUTER_API_KEY", KEY)
    settings = load_settings(root=REPO_ROOT)
    assert settings.api_key == KEY


@pytest.mark.parametrize(
    ("relative", "expected"),
    [
        ("config/roles.toml", "roles"),
        ("config/versions.toml", "versions"),
        ("prompts/rules.md", "rules.md"),
        ("prompts/advocate.md", "advocate.md"),
        ("prompts/judge.md", "judge.md"),
        ("evidence/TRB-JS-001.toml", "TRB-JS-001.toml"),
        ("cases/TRB-JS-001/charge_sheet.json", "TRB-JS-001"),
        (
            "cases/TRB-JS-001/advocates/jon-snow.md",
            "jon-snow",
        ),
        ("cases/TRB-JS-001/judges/judge-a.md", "judge-a"),
    ],
)
def test_settings_missing_file_is_refused_with_its_name(
    tmp_path: Path, relative: str, expected: str
) -> None:
    """Settings: a missing config file stops the app and names it."""
    root = copy_tree(tmp_path)
    (root / relative).unlink()
    with pytest.raises(SettingsError) as exc:
        load_settings(root=root, env=ENV)
    assert expected in str(exc.value)


def test_settings_broken_versions_is_refused_before_start(tmp_path: Path) -> None:
    """Settings: VER-2 failure stops the app and never names the key."""
    root = copy_tree(tmp_path)
    versions_path = root / "config" / "versions.toml"
    text = versions_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    changed = 0
    for index, line in enumerate(lines):
        if line.startswith(("judge-a =", "judge-c =")):
            role = line.split("=", 1)[0].strip()
            lines[index] = f'{role} = "fake/duplicate"'
            changed += 1
    assert changed == 2
    versions_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(SettingsError) as exc:
        load_settings(root=root, env=ENV)
    assert "same model" in str(exc.value)
    assert KEY not in str(exc.value)


def test_settings_broken_prompt_placeholder_is_refused(tmp_path: Path) -> None:
    """Settings: a prompt without its placeholders stops the app."""
    root = copy_tree(tmp_path)
    judge_path = root / "prompts" / "judge.md"
    judge_path.write_text(
        judge_path.read_text(encoding="utf-8").replace("{{rules}}", "RULES"),
        encoding="utf-8",
    )
    with pytest.raises(SettingsError) as exc:
        load_settings(root=root, env=ENV)
    assert "{{rules}}" in str(exc.value)
    assert KEY not in str(exc.value)


def test_settings_never_prints_or_leaks_the_key(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """LOG-3: loading settings prints nothing and never leaks the key."""
    root = copy_tree(tmp_path)
    load_settings(root=root, env=ENV)
    captured = capsys.readouterr()
    assert KEY not in captured.out
    assert KEY not in captured.err

    versions_path = root / "config" / "versions.toml"
    versions_path.write_text("not toml = [", encoding="utf-8")
    with pytest.raises(SettingsError) as exc:
        load_settings(root=root, env=ENV)
    assert KEY not in str(exc.value)
    captured = capsys.readouterr()
    assert KEY not in captured.out
    assert KEY not in captured.err


def test_settings_unknown_case_lookup_is_refused() -> None:
    """Settings: a case outside the loaded cases is refused."""
    settings = load_settings(root=REPO_ROOT, env=ENV)
    with pytest.raises(SettingsError) as exc:
        settings.case("TRB-JS-999")
    assert "TRB-JS-999" in str(exc.value)
