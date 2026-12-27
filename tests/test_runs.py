from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest

from tribunal.model_client import AttemptRecord
from tribunal.runs import (
    ATTEMPT_STATES,
    ROLE_STATES,
    RUN_STATES,
    AttemptEntry,
    Run,
    RunRegister,
)

ROLE_IDS = (
    "jon-snow",
    "tyrion-lannister",
    "daenerys-targaryen",
    "grey-worm",
    "judge-a",
    "judge-b",
    "judge-c",
)


def snapshot() -> dict[str, Any]:
    return {
        "version": 1,
        "sheet": {"case_id": "TRB-JS-001", "question": "Was it justified?"},
        "approved_events": [{"id": "S1", "text": "An event."}],
        "profiles": {"judge-a": "Profile A."},
        "prompts": {"rules": "Rules.", "advocate": "A", "judge": "J"},
        "call_settings": {"temperature": 0.7},
        "role_models": {role: "fake/one" for role in ROLE_IDS},
        "commit": "abc123",
    }


def make_run(run_id: str | None = None, now: float = 100.0) -> Run:
    return Run.create(
        version=1,
        snapshot=snapshot(),
        role_ids=ROLE_IDS,
        now=now,
        run_id=run_id,
    )


def record(**overrides: Any) -> AttemptRecord:
    values: dict[str, Any] = {
        "model_asked": "fake/one",
        "model_reported": "fake/one",
        "company_reported": "Provider One",
        "request_id": "req-1",
        "tokens_in": 10,
        "tokens_out": 20,
        "cost": 0.5,
        "start": 100.0,
        "end": 101.0,
        "outcome": "ok",
        "http_status": 200,
        "error_code": None,
        "retry_after_seconds": None,
        "provider_error": None,
    }
    values.update(overrides)
    return AttemptRecord(**values)


def test_run_id_is_random_and_cannot_be_guessed() -> None:
    """SEC-4: each run gets a random, long, URL-safe identifier."""
    first = make_run()
    second = make_run()
    assert first.id != second.id
    assert len(first.id) >= 40
    assert len(set(first.id) - set(
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
    )) == 0


def test_run_starts_arguing_with_7_roles_waiting() -> None:
    """Architecture 6: a new run holds 7 waiting roles and argues first."""
    run = make_run(now=123.0)
    assert run.state == "arguing"
    assert run.version == 1
    assert run.started_at == 123.0
    assert run.finished_at is None
    assert list(run.roles) == list(ROLE_IDS)
    for entry in run.roles.values():
        assert entry.state == "waiting"
        assert entry.answer is None
        assert entry.failure_reason is None
        assert entry.changed_at == 123.0
    assert run.attempts == []
    assert run.cost == 0.0
    assert run.tokens_in == 0
    assert run.tokens_out == 0
    assert run.tokens == 0
    assert set(RUN_STATES) == {
        "arguing",
        "judging",
        "complete",
        "incomplete",
        "failed",
    }
    assert set(ROLE_STATES) == {"waiting", "working", "done", "failed", "not run"}
    assert set(ATTEMPT_STATES) == {
        "sent",
        "ok",
        "timeout",
        "network",
        "busy",
        "refused",
        "wrong model",
        "empty",
        "malformed",
    }


def test_attempt_is_entered_before_sent_and_completed_afterwards() -> None:
    """LOG-1: an attempt exists with outcome sent before the call completes."""
    run = make_run()
    entry = run.begin_attempt(
        role_id="jon-snow",
        attempt=1,
        call=1,
        model_asked="fake/one",
        start=200.0,
    )
    assert run.attempts == [entry]
    assert entry.role == "jon-snow"
    assert entry.attempt == 1
    assert entry.call == 1
    assert entry.model_asked == "fake/one"
    assert entry.start == 200.0
    assert entry.end is None
    assert entry.outcome == "sent"
    assert entry.model_reported is None
    assert entry.tokens_in is None
    assert run.cost is None
    assert run.tokens is None

    entry.complete(record(http_status=503, provider_error="busy now"))
    assert entry.outcome == "ok"
    assert entry.model_reported == "fake/one"
    assert entry.company_reported == "Provider One"
    assert entry.tokens_in == 10
    assert entry.tokens_out == 20
    assert entry.cost == 0.5
    assert entry.http_status == 503
    assert entry.provider_error == "busy now"
    assert run.cost == 0.5
    assert run.tokens_in == 10
    assert run.tokens_out == 20
    assert run.tokens == 30


def test_run_cost_and_tokens_are_sums_or_none_if_any_unknown() -> None:
    """LOG-2 / run sums: unknown in any attempt makes the run total unknown."""
    run = make_run()
    first = run.begin_attempt(
        role_id="jon-snow", attempt=1, call=1, model_asked="fake/one", start=1.0
    )
    first.complete(record(cost=0.25, tokens_in=10, tokens_out=20))
    second = run.begin_attempt(
        role_id="judge-a", attempt=1, call=1, model_asked="fake/one", start=2.0
    )
    second.complete(record(cost=0.5, tokens_in=5, tokens_out=7))
    assert run.cost == 0.75
    assert run.tokens_in == 15
    assert run.tokens_out == 27
    assert run.tokens == 42

    busy = run.begin_attempt(
        role_id="judge-b", attempt=1, call=1, model_asked="fake/one", start=3.0
    )
    busy.complete(
        record(
            outcome="busy",
            tokens_in=None,
            tokens_out=None,
            cost=None,
            http_status=429,
        )
    )
    assert run.cost is None
    assert run.tokens_in is None
    assert run.tokens_out is None
    assert run.tokens is None


def test_run_keeps_zero_values_given_by_provider() -> None:
    """LOG-2: a zero the provider gives stays zero, not unknown."""
    run = make_run()
    entry = run.begin_attempt(
        role_id="jon-snow", attempt=1, call=1, model_asked="fake/one", start=1.0
    )
    entry.complete(record(cost=0.0, tokens_in=0, tokens_out=0))
    assert run.cost == 0.0
    assert run.tokens_in == 0
    assert run.tokens_out == 0
    assert run.tokens == 0
    assert run.cost is not None
    assert run.tokens is not None


def test_run_to_dict_and_from_dict_roundtrip_loses_nothing() -> None:
    """LOG-4 / architecture 6: the whole run goes to JSON and back unchanged."""
    run = make_run(run_id="fixed-id", now=50.0)
    run.snapshot["note"] = "unicode \u2603 and null"
    run.mark_role_working("jon-snow", 51.0)
    run.mark_role_done("jon-snow", {"position": "Jon was justified.", "n": 3}, 52.0)
    run.mark_role_failed("tyrion-lannister", "The provider refused the call.", 53.0)
    run.mark_role_not_run("judge-a", "Not run.", 54.0)
    entry = run.begin_attempt(
        role_id="jon-snow", attempt=1, call=1, model_asked="fake/one", start=51.0
    )
    entry.complete(
        record(
            outcome="malformed",
            http_status=200,
            error_code="rate_limit_exceeded",
            retry_after_seconds=12.5,
            provider_error="bad answer",
            start=51.0,
            end=51.25,
        ),
        raw_excerpt="{\"partial\": \u00e9" + "x" * 100,
    )
    run.state = "judging"
    run.finished_at = 60.0

    data = run.to_dict()
    text = json.dumps(data, ensure_ascii=False)
    loaded = json.loads(text)
    again = Run.from_dict(loaded)
    assert again == run
    assert again.to_dict() == data
    assert json.loads(run.to_json()) == data
    assert Run.from_json(run.to_json()) == run
    assert again.roles["jon-snow"].answer == {
        "position": "Jon was justified.",
        "n": 3,
    }
    assert again.attempts[0].raw_excerpt == entry.raw_excerpt
    assert again.attempts[0].error_code == "rate_limit_exceeded"
    assert again.attempts[0].retry_after_seconds == 12.5
    assert again.attempts[0].http_status == 200
    assert again.attempts[0].provider_error == "bad answer"
    assert again.snapshot["note"] == "unicode \u2603 and null"
    # The loaded copy shares nothing with the original.
    again.roles["jon-snow"].answer["position"] = "changed"
    assert run.roles["jon-snow"].answer["position"] == "Jon was justified."


def test_run_from_dict_refuses_unknown_states() -> None:
    data = make_run().to_dict()
    data["state"] = "thinking"
    with pytest.raises(ValueError):
        Run.from_dict(data)
    data = make_run().to_dict()
    data["roles"]["judge-a"]["state"] = "dreaming"
    with pytest.raises(ValueError):
        Run.from_dict(data)
    run = make_run()
    entry = run.begin_attempt(
        role_id="judge-a", attempt=1, call=1, model_asked="fake/one", start=1.0
    )
    entry.outcome = "invented"
    with pytest.raises(ValueError):
        Run.from_dict(run.to_dict())


def test_attempt_entry_roundtrip_keeps_every_field() -> None:
    data = AttemptEntry(
        role="judge-a",
        attempt=2,
        call=3,
        model_asked="fake/one",
        model_reported="fake/one",
        company_reported="Company",
        request_id="req",
        tokens_in=1,
        tokens_out=2,
        cost=0.0,
        start=1.0,
        end=2.0,
        outcome="malformed",
        http_status=502,
        error_code=502,
        retry_after_seconds=0.0,
        provider_error="no",
        raw_excerpt="cut",
    )
    assert AttemptEntry.from_dict(data.to_dict()) == data
    assert data.to_dict()["raw_excerpt"] == "cut"


def test_register_keeps_only_the_last_20_runs() -> None:
    """Architecture 6: the app keeps the last 20 runs."""
    register = RunRegister()
    runs = []
    for index in range(25):
        run = make_run(run_id=f"run-{index}")
        register.add(run, f"token-{index}")
        runs.append(run)
    assert len(register) == 20
    assert register.max_runs == 20
    assert register.get("run-0") is None
    assert register.find_by_token("token-0") is None
    assert register.get("run-4") is None
    for index in range(5, 25):
        assert register.get(f"run-{index}") is runs[index]
        assert register.find_by_token(f"token-{index}") is runs[index]
    assert register.runs == tuple(runs[5:])


def test_register_returns_the_same_run_for_the_same_start_token() -> None:
    """LIM-4: pressing start twice with one token gives one run."""
    register = RunRegister()
    first = make_run(run_id="first")
    second = make_run(run_id="second")
    assert register.add(first, "same-token") is first
    assert register.find_by_token("same-token") is first
    assert register.add(second, "same-token") is first
    assert register.find_by_token("same-token") is first
    assert len(register) == 1
    assert register.get("second") is None


def test_register_allows_only_one_working_run() -> None:
    """LIM-3: the register knows the one run that is still working."""
    register = RunRegister()
    assert register.working() is None
    done = make_run(run_id="done")
    done.state = "complete"
    register.add(done, "t1")
    assert register.working() is None
    working = make_run(run_id="working")
    working.state = "arguing"
    register.add(working, "t2")
    assert register.working() is working
    working.state = "judging"
    assert register.working() is working
    working.state = "incomplete"
    assert register.working() is None
    failed = make_run(run_id="failed")
    failed.state = "failed"
    register.add(failed, "t3")
    assert register.working() is None


def test_register_exclusive_lock_serialises_callers() -> None:
    register = RunRegister()
    order: list[str] = []

    async def worker(name: str, pause: float) -> None:
        async with register.exclusive():
            order.append(f"{name}-in")
            await asyncio.sleep(pause)
            order.append(f"{name}-out")

    async def run() -> None:
        await asyncio.gather(worker("a", 0.01), worker("b", 0.0))

    asyncio.run(run())
    assert order == ["a-in", "a-out", "b-in", "b-out"]


def test_register_refuses_bad_max_runs() -> None:
    for bad in (0, -1, True, 1.5):
        with pytest.raises(ValueError):
            RunRegister(bad)  # type: ignore[arg-type]
