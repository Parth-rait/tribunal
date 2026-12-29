from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from tribunal.roles import load_roles
from tribunal.versions import (
    CallSettings,
    VersionsError,
    canonical_model_key,
    load_versions,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
ROLE_IDS = (
    "jon-snow",
    "tyrion-lannister",
    "daenerys-targaryen",
    "grey-worm",
    "judge-a",
    "judge-b",
    "judge-c",
)

CALL_BLOCK = """
[call]
temperature = 0.7
max_output_tokens = 6000
timeout_seconds = 120
attempts = 2
response_format = "json_object"
reasoning_effort = "low"
require_parameters = true
"""


def config_text(
    v1_extra: str = "",
    v2_models: dict[str, str] | None = None,
    call_block: str = CALL_BLOCK,
    v1_model: str = "fake/shared",
) -> str:
    models = v2_models or {
        role: f"fake/model-{index}" for index, role in enumerate(ROLE_IDS)
    }
    model_lines = "\n".join(f'{role} = "{models[role]}"' for role in models)
    return (
        call_block
        + f'\n[versions.1]\nlabel = "Version 1"\nall_roles = "{v1_model}"\n'
        + v1_extra
        + '\n[versions.2]\nlabel = "Version 2"\n\n[versions.2.models]\n'
        + model_lines
        + "\n"
    )


def write_versions(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "versions.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_ver_1_actual_version_1_uses_one_model_for_all_7_roles() -> None:
    """VER-1: in version 1 all 7 roles use the same model."""
    roles = load_roles(
        REPO_ROOT / "config" / "roles.toml",
        REPO_ROOT / "cases" / "TRB-JS-001",
    )
    versions = load_versions(REPO_ROOT / "config" / "versions.toml", roles.role_ids)
    resolved = versions.resolve(1)
    assert set(resolved.role_models) == set(roles.role_ids)
    assert len(resolved.role_models) == 7
    assert len(set(resolved.role_models.values())) == 1
    assert resolved.label.strip()


def test_ver_1_version_1_naming_models_per_role_is_refused(tmp_path: Path) -> None:
    """VER-1: version 1 must not name models per role."""
    text = config_text(
        v1_extra=(
            '\n[versions.1.models]\njon-snow = "fake/a"\n'
            'judge-a = "fake/b"\n'
        )
    )
    # The duplicate table header is appended after the existing values; write a
    # simple valid TOML with the extra table instead.
    text = CALL_BLOCK + """
[versions.1]
label = "Version 1"
all_roles = "fake/shared"

[versions.1.models]
jon-snow = "fake/a"
judge-a = "fake/b"

[versions.2]
label = "Version 2"

[versions.2.models]
jon-snow = "fake/a"
tyrion-lannister = "fake/b"
daenerys-targaryen = "fake/c"
grey-worm = "fake/d"
judge-a = "fake/e"
judge-b = "fake/f"
judge-c = "fake/g"
"""
    path = write_versions(tmp_path, text)
    with pytest.raises(VersionsError) as exc:
        load_versions(path, ROLE_IDS)
    assert "version 1" in str(exc.value)
    assert "models" in str(exc.value)


def test_ver_2_actual_version_2_uses_7_different_models() -> None:
    """VER-2: in version 2 the 7 roles use 7 different models."""
    roles = load_roles(
        REPO_ROOT / "config" / "roles.toml",
        REPO_ROOT / "cases" / "TRB-JS-001",
    )
    versions = load_versions(REPO_ROOT / "config" / "versions.toml", roles.role_ids)
    resolved = versions.resolve(2)
    assert set(resolved.role_models) == set(roles.role_ids)
    assert len(resolved.role_models) == 7
    assert len(set(resolved.role_models.values())) == 7
    keys = {canonical_model_key(model) for model in resolved.role_models.values()}
    assert len(keys) == 7
    assert resolved.label.strip()


def test_ver_2_missing_role_is_refused(tmp_path: Path) -> None:
    """VER-2: version 2 missing a role is refused."""
    models = {role: f"fake/model-{i}" for i, role in enumerate(ROLE_IDS) if role != "judge-c"}
    path = write_versions(tmp_path, config_text(v2_models=models))
    with pytest.raises(VersionsError) as exc:
        load_versions(path, ROLE_IDS)
    assert "judge-c" in str(exc.value)
    assert "missing" in str(exc.value)


def test_ver_2_unknown_role_is_refused(tmp_path: Path) -> None:
    """VER-2: version 2 naming an unknown role is refused."""
    models = {role: f"fake/model-{i}" for i, role in enumerate(ROLE_IDS)}
    models["extra-role"] = "fake/extra"
    path = write_versions(tmp_path, config_text(v2_models=models))
    with pytest.raises(VersionsError) as exc:
        load_versions(path, ROLE_IDS)
    assert "extra-role" in str(exc.value)
    assert "unknown" in str(exc.value)


def test_ver_2_same_model_for_two_roles_is_refused(tmp_path: Path) -> None:
    """VER-2: version 2 giving one model to two roles is refused."""
    models = {role: f"fake/model-{i}" for i, role in enumerate(ROLE_IDS)}
    models["judge-b"] = models["judge-a"]
    path = write_versions(tmp_path, config_text(v2_models=models))
    with pytest.raises(VersionsError) as exc:
        load_versions(path, ROLE_IDS)
    assert "same model" in str(exc.value)
    assert "judge-a" in str(exc.value)
    assert "judge-b" in str(exc.value)


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("fake/model-a", "fake/model-a:free"),
        ("fake/model-a", "fake/model-a:nitro"),
        ("fake/model-a", "fake/model-a:thinking"),
        ("fake/model-a", "FAKE/MODEL-A:free"),
        ("fake/model-a", "fake/model-a-2026-12-24"),
        ("fake/model-a", "fake/model-a-20261224"),
        ("fake/model-a:free", "fake/model-a-2026-12-24:free"),
    ],
)
def test_ver_2_variant_of_one_model_counts_as_the_same(
    first: str, second: str, tmp_path: Path
) -> None:
    """VER-2: variants such as x, x:free and X:free count as the same model."""
    models = {role: f"fake/model-{i}" for i, role in enumerate(ROLE_IDS)}
    models["jon-snow"] = first
    models["judge-a"] = second
    path = write_versions(tmp_path, config_text(v2_models=models))
    with pytest.raises(VersionsError) as exc:
        load_versions(path, ROLE_IDS)
    assert "same model" in str(exc.value)


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        ("x", "x"),
        ("x:free", "x"),
        ("x:nitro", "x"),
        ("x:thinking", "x"),
        ("X:free", "x"),
        ("FAKE/Model-A-2026-12-24:free", "fake/model-a"),
    ],
)
def test_ver_2_canonical_model_key_ignores_variant_and_case(
    model: str, expected: str
) -> None:
    """VER-2: any suffix after a colon and capitals make no difference."""
    assert canonical_model_key(model) == expected


@pytest.mark.parametrize("model", (" fake/shared", "fake/shared ", " fake/shared "))
def test_ver_2_version_1_refuses_model_name_with_spaces_around(
    model: str, tmp_path: Path
) -> None:
    """VER-2: a model name with spaces around it is refused."""
    path = write_versions(tmp_path, config_text(v1_model=model))
    with pytest.raises(VersionsError) as exc:
        load_versions(path, ROLE_IDS)
    assert "space" in str(exc.value)


@pytest.mark.parametrize("model", (" fake/model-0", "fake/model-0 "))
def test_ver_2_version_2_refuses_model_name_with_spaces_around(
    model: str, tmp_path: Path
) -> None:
    """VER-2: a version 2 model name with spaces around it is refused."""
    models = {role: f"fake/model-{i}" for i, role in enumerate(ROLE_IDS)}
    models["jon-snow"] = model
    path = write_versions(tmp_path, config_text(v2_models=models))
    with pytest.raises(VersionsError) as exc:
        load_versions(path, ROLE_IDS)
    assert "space" in str(exc.value)


@pytest.mark.parametrize("router", ("openrouter/auto", "OpenRouter/auto"))
def test_ver_6_openrouter_router_in_version_1_is_refused(
    router: str, tmp_path: Path
) -> None:
    """VER-6: an automatic router is refused in version 1."""
    path = write_versions(tmp_path, config_text(v1_model=router))
    with pytest.raises(VersionsError) as exc:
        load_versions(path, ROLE_IDS)
    assert "router" in str(exc.value)


@pytest.mark.parametrize("router", ("openrouter/auto", "OpenRouter/auto"))
def test_ver_6_openrouter_router_in_version_2_is_refused(
    router: str, tmp_path: Path
) -> None:
    """VER-6: an automatic router is refused in version 2."""
    models = {role: f"fake/model-{i}" for i, role in enumerate(ROLE_IDS)}
    models["judge-a"] = router
    path = write_versions(tmp_path, config_text(v2_models=models))
    with pytest.raises(VersionsError) as exc:
        load_versions(path, ROLE_IDS)
    assert "router" in str(exc.value)


def test_ver_2_valid_config_returns_complete_role_list(tmp_path: Path) -> None:
    """VER-2: a valid version 2 returns a model for every role."""
    path = write_versions(tmp_path, config_text())
    versions = load_versions(path, ROLE_IDS)
    resolved = versions.resolve(2)
    assert tuple(resolved.role_models) == ROLE_IDS
    assert len(resolved.role_models) == 7


def test_versions_shared_call_settings_are_returned() -> None:
    """Versions: both versions get the shared call settings from the file."""
    roles = load_roles(
        REPO_ROOT / "config" / "roles.toml",
        REPO_ROOT / "cases" / "TRB-JS-001",
    )
    config = tomllib.loads(
        (REPO_ROOT / "config" / "versions.toml").read_text(encoding="utf-8")
    )
    versions = load_versions(REPO_ROOT / "config" / "versions.toml", roles.role_ids)
    expected = config["call"]
    one = versions.resolve(1)
    two = versions.resolve(2)
    assert one.call_settings == two.call_settings
    assert isinstance(one.call_settings, CallSettings)
    assert one.call_settings.temperature == expected["temperature"]
    assert one.call_settings.max_output_tokens == expected["max_output_tokens"]
    assert one.call_settings.timeout_seconds == expected["timeout_seconds"]
    assert one.call_settings.attempts == expected["attempts"]
    assert one.call_settings.response_format == expected["response_format"]
    assert one.call_settings.reasoning_effort == expected["reasoning_effort"]
    assert one.call_settings.require_parameters == expected["require_parameters"]


def test_versions_missing_call_setting_is_refused(tmp_path: Path) -> None:
    """Versions: a missing shared call setting is refused."""
    call_block = CALL_BLOCK.replace("attempts = 2\n", "")
    path = write_versions(tmp_path, config_text(call_block=call_block))
    with pytest.raises(VersionsError) as exc:
        load_versions(path, ROLE_IDS)
    assert "attempts" in str(exc.value)


def test_versions_missing_reasoning_effort_is_refused(tmp_path: Path) -> None:
    """Versions: reasoning_effort is a required call setting."""
    call_block = CALL_BLOCK.replace('reasoning_effort = "low"\n', "")
    path = write_versions(tmp_path, config_text(call_block=call_block))
    with pytest.raises(VersionsError) as exc:
        load_versions(path, ROLE_IDS)
    assert "reasoning_effort" in str(exc.value)


@pytest.mark.parametrize(
    "value",
    ('"none"', '"LOW"', '"max"', '""', '"medium "', "1", "true", "[]"),
)
def test_versions_reasoning_effort_must_be_low_medium_or_high(
    value: str, tmp_path: Path
) -> None:
    """Versions: any reasoning_effort other than low, medium or high is refused."""
    call_block = CALL_BLOCK.replace(
        'reasoning_effort = "low"', f"reasoning_effort = {value}"
    )
    path = write_versions(tmp_path, config_text(call_block=call_block))
    with pytest.raises(VersionsError) as exc:
        load_versions(path, ROLE_IDS)
    assert "reasoning_effort" in str(exc.value)


@pytest.mark.parametrize("effort", ("low", "medium", "high"))
def test_versions_reasoning_effort_accepts_low_medium_and_high(
    effort: str, tmp_path: Path
) -> None:
    """Versions: reasoning_effort accepts low, medium and high."""
    call_block = CALL_BLOCK.replace(
        'reasoning_effort = "low"', f'reasoning_effort = "{effort}"'
    )
    path = write_versions(tmp_path, config_text(call_block=call_block))
    versions = load_versions(path, ROLE_IDS)
    assert versions.call_settings.reasoning_effort == effort


@pytest.mark.parametrize("attempts", (0, 1, 3, 9))
def test_fail_1_d30_attempts_must_be_2(attempts: int, tmp_path: Path) -> None:
    """FAIL-1, D30: attempts must be exactly 2."""
    call_block = CALL_BLOCK.replace("attempts = 2", f"attempts = {attempts}")
    path = write_versions(tmp_path, config_text(call_block=call_block))
    with pytest.raises(VersionsError) as exc:
        load_versions(path, ROLE_IDS)
    assert "attempts" in str(exc.value)


@pytest.mark.parametrize("temperature", ("-4", "2.5", "nan", "inf"))
def test_d30_temperature_must_be_finite_from_0_to_2(
    temperature: str, tmp_path: Path
) -> None:
    """D30: temperature must be a finite number from 0 to 2."""
    call_block = CALL_BLOCK.replace(
        "temperature = 0.7", f"temperature = {temperature}"
    )
    path = write_versions(tmp_path, config_text(call_block=call_block))
    with pytest.raises(VersionsError) as exc:
        load_versions(path, ROLE_IDS)
    assert "temperature" in str(exc.value)


def test_d30_temperature_at_limits_passes(tmp_path: Path) -> None:
    """D30: temperatures 0 and 2 are accepted."""
    for temperature in ("0", "2"):
        call_block = CALL_BLOCK.replace(
            "temperature = 0.7", f"temperature = {temperature}"
        )
        path = write_versions(tmp_path, config_text(call_block=call_block))
        assert load_versions(path, ROLE_IDS)


@pytest.mark.parametrize("field", ("max_output_tokens", "timeout_seconds"))
@pytest.mark.parametrize("value", (0, -1))
def test_d30_other_numbers_must_be_above_0(
    field: str, value: int, tmp_path: Path
) -> None:
    """D30: max_output_tokens and timeout_seconds must be above 0."""
    lines = {
        "max_output_tokens": "max_output_tokens = 6000",
        "timeout_seconds": "timeout_seconds = 120",
    }
    call_block = CALL_BLOCK.replace(lines[field], f"{field} = {value}")
    path = write_versions(tmp_path, config_text(call_block=call_block))
    with pytest.raises(VersionsError) as exc:
        load_versions(path, ROLE_IDS)
    assert field in str(exc.value)


def test_ver_5_no_model_name_is_in_code() -> None:
    """VER-5: no code contains a model name; only config/versions.toml assigns them."""
    config = tomllib.loads(
        (REPO_ROOT / "config" / "versions.toml").read_text(encoding="utf-8")
    )
    model_names = {config["versions"]["1"]["all_roles"]}
    model_names.update(config["versions"]["2"]["models"].values())
    assert model_names
    code_files = [
        path
        for root in (REPO_ROOT / "src", REPO_ROOT / "tests")
        for path in root.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    ]
    for path in code_files:
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for model_name in model_names:
            assert model_name not in text, f"{model_name} appears in {path}"
