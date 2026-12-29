"""Check whether argument order changes a judge's answer, from a complete run.

    uv run --env-file .env python tools/order_test.py --run run.json --out order.json

Each of the three judges is asked twice more: once with the four saved arguments
in the saved order and once in reverse. The run file's snapshot supplies every
input, prompt, profile, model and call setting. This tool lives outside the app.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import sys
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from tribunal.contracts import AdvocateArgument, ChargeSheet, MalformedAnswer, parse_answer
from tribunal.evidence import Event, number_evidence
from tribunal.model_client import AttemptRecord, ModelClient
from tribunal.prompts import Prompts, judge_messages
from tribunal.roles import Advocate, Judge, Roles
from tribunal.runs import Run
from tribunal.settings import Settings, SettingsError, load_settings
from tribunal.versions import CallSettings
from tribunal.workflow import MIN_CREDIT_DOLLARS

MAX_CONCURRENT_CALLS = 3


class OrderTestError(Exception):
    """The order test cannot run, with a sentence for the reader."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--run",
        type=Path,
        required=True,
        help="a complete run JSON file",
    )
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="file to write the order-test JSON to",
    )
    return parser


def _redact(text: str, key: str) -> str:
    if key and key in text:
        return text.replace(key, "[redacted]")
    return text


def _load_complete_run(path: Path) -> Run:
    try:
        run = Run.from_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise OrderTestError(f"Could not read the run file: {exc}") from exc
    if run.state != "complete":
        raise OrderTestError(
            "The order test needs a complete run file; "
            f"this run is {run.state!r}."
        )
    snapshot = run.snapshot
    if not isinstance(snapshot, Mapping):
        raise OrderTestError("The run file has no snapshot, so no inputs are saved.")
    for part in ("sheet", "approved_events", "profiles", "prompts", "call_settings", "role_models"):
        if part not in snapshot:
            raise OrderTestError(
                f"The complete run file has no saved {part!r} in its snapshot."
            )
    return run


async def _check_credit(client: ModelClient) -> None:
    value = await client.credit_left()
    if type(value) not in (int, float):
        raise OrderTestError(
            "The app could not check how much credit is left, so no order "
            "test was started."
        )
    number = float(value)
    if not math.isfinite(number) or number < MIN_CREDIT_DOLLARS:
        raise OrderTestError(
            "The credit for new calls is used up, so no order test was "
            "started. The app needs at least "
            f"${MIN_CREDIT_DOLLARS:.2f} of credit."
        )


def _snapshot_inputs(
    run: Run, settings: Settings
) -> tuple[
    ChargeSheet,
    tuple[Any, ...],
    frozenset[str],
    Prompts,
    Roles,
    Mapping[str, str],
    CallSettings,
    dict[str, AdvocateArgument],
]:
    snapshot = run.snapshot
    try:
        sheet = ChargeSheet.model_validate(snapshot["sheet"])
        events = tuple(Event(**item) for item in snapshot["approved_events"])
        evidence = number_evidence(sheet.agreed_facts, events)
        evidence_numbers = frozenset(item.number for item in evidence)
        prompts = Prompts(**snapshot["prompts"])
        profiles = snapshot["profiles"]
        roles = Roles(
            advocates=tuple(
                Advocate(role.id, role.name, role.side, profiles[role.id])
                for role in settings.roles.advocates
            ),
            judges=tuple(
                Judge(role.id, role.name, profiles[role.id])
                for role in settings.roles.judges
            ),
        )
        role_models = snapshot["role_models"]
        call_settings = CallSettings(**snapshot["call_settings"])
        arguments: dict[str, AdvocateArgument] = {}
        for advocate in roles.advocates:
            entry = run.roles.get(advocate.id)
            if entry is None or entry.state != "done" or entry.answer is None:
                raise OrderTestError(
                    "The run file does not hold all four saved advocate "
                    "arguments, so the order test was not started."
                )
            arguments[advocate.id] = AdvocateArgument.model_validate(entry.answer)
    except OrderTestError:
        raise
    except Exception as exc:
        raise OrderTestError(
            f"The run file's snapshot could not be used: {exc}"
        ) from exc
    if not isinstance(role_models, Mapping):
        raise OrderTestError("The run file's saved role models are not usable.")
    return (
        sheet,
        evidence,
        evidence_numbers,
        prompts,
        roles,
        role_models,
        call_settings,
        arguments,
    )


def _attempt_dict(record: AttemptRecord, outcome: str) -> dict[str, Any]:
    return {
        "outcome": outcome,
        "model_asked": record.model_asked,
        "tokens_in": record.tokens_in,
        "tokens_out": record.tokens_out,
        "cost": record.cost,
        "seconds": (
            None
            if record.start is None or record.end is None
            else max(0.0, float(record.end) - float(record.start))
        ),
        "http_status": record.http_status,
        "error_code": record.error_code,
    }


def _total_cost(attempts: Sequence[Mapping[str, Any]]) -> float | None:
    if not attempts or any(item.get("cost") is None for item in attempts):
        return None
    total = 0.0
    for item in attempts:
        total += float(item["cost"])
    return total


def _failure_reason(outcome: str, attempts: int, detail: str | None) -> str:
    times = f"{attempts} attempt" if attempts == 1 else f"{attempts} attempts"
    if outcome == "malformed":
        suffix = f": {detail}" if detail else ""
        return f"The answer was not in the required form after {times}{suffix}."
    if outcome == "timeout":
        return f"The model did not answer within the time limit after {times}."
    if outcome == "network":
        return f"The app could not reach the model provider after {times}."
    if outcome == "wrong model":
        return (
            "The provider reported a different model than the one asked for "
            f"after {times}."
        )
    if outcome == "empty":
        return f"The model returned an empty answer after {times}."
    if outcome == "refused":
        return f"The model provider refused the call after {times}."
    if outcome == "busy":
        return f"The model provider was busy after {times}."
    return f"The role failed after {times} ({outcome})."


async def _one_call(
    *,
    client: ModelClient,
    model: str,
    messages: list[dict[str, str]],
    call_settings: CallSettings,
    evidence_numbers: frozenset[str],
    key: str,
    semaphore: asyncio.Semaphore,
) -> dict[str, Any]:
    attempts: list[dict[str, Any]] = []
    started = time.perf_counter()
    last_outcome = "failed"
    last_detail: str | None = None
    max_attempts = 2
    if type(call_settings.attempts) is int and call_settings.attempts > 0:
        max_attempts = call_settings.attempts
    async with semaphore:
        for _attempt in range(max_attempts):
            raw_text, record = await client.call(model, messages, call_settings)
            outcome = record.outcome
            detail: str | None = None
            if outcome == "ok":
                try:
                    parsed = parse_answer(raw_text, "judge", evidence_numbers)
                except MalformedAnswer as exc:
                    outcome = "malformed"
                    detail = _redact(str(exc), key)
                    attempts.append(_attempt_dict(record, outcome))
                    last_outcome = outcome
                    last_detail = detail
                    continue
                attempts.append(_attempt_dict(record, "ok"))
                seconds = max(0.0, time.perf_counter() - started)
                return {
                    "state": "done",
                    "answer": parsed.model_dump(mode="json"),
                    "verdict": parsed.verdict,
                    "failure_reason": None,
                    "attempts": attempts,
                    "cost": _total_cost(attempts),
                    "seconds": seconds,
                }
            if outcome == "malformed":
                detail = "the answer was cut off or not valid JSON"
            attempts.append(_attempt_dict(record, outcome))
            last_outcome = outcome
            last_detail = detail
            if outcome == "refused":
                break
    seconds = max(0.0, time.perf_counter() - started)
    reason = _failure_reason(last_outcome, len(attempts), last_detail)
    return {
        "state": "failed",
        "answer": None,
        "verdict": None,
        "failure_reason": _redact(reason, key),
        "attempts": attempts,
        "cost": _total_cost(attempts),
        "seconds": seconds,
    }


def _outcome_label(result: Mapping[str, Any]) -> str:
    if result.get("state") == "done" and isinstance(result.get("verdict"), str):
        return str(result["verdict"])
    return "failed"


async def run_command(
    args: argparse.Namespace,
    *,
    settings: Settings | None = None,
    client: ModelClient | None = None,
    out_stream: Any = None,
    err_stream: Any = None,
) -> int:
    stdout = sys.stdout if out_stream is None else out_stream
    stderr = sys.stderr if err_stream is None else err_stream
    if settings is None:
        try:
            settings = load_settings()
        except SettingsError as exc:
            print(f"Settings error: {exc}", file=stderr)
            return 1
    if client is None:
        client = ModelClient(settings.api_key)
    try:
        run = _load_complete_run(args.run)
        (
            sheet,
            evidence,
            evidence_numbers,
            prompts,
            roles,
            role_models,
            call_settings,
            arguments,
        ) = _snapshot_inputs(run, settings)
        await _check_credit(client)
        for judge in roles.judges:
            if not isinstance(role_models.get(judge.id), str) or not str(
                role_models.get(judge.id)
            ).strip():
                raise OrderTestError(
                    f"The run file has no saved model for judge {judge.id!r}."
                )
        official_verdicts: dict[str, str] = {}
        for judge in roles.judges:
            entry = run.roles.get(judge.id)
            answer = entry.answer if entry is not None else None
            verdict = (
                answer.get("verdict") if isinstance(answer, Mapping) else None
            )
            official_verdicts[judge.id] = (
                verdict if isinstance(verdict, str) and verdict else "unknown"
            )
        canonical = tuple(advocate.id for advocate in roles.advocates)
        reversed_order = tuple(reversed(canonical))
        semaphore = asyncio.Semaphore(MAX_CONCURRENT_CALLS)
        jobs: list[tuple[str, str, Any]] = []
        for judge in roles.judges:
            model = str(role_models[judge.id])
            for label, order in (
                ("same_order", canonical),
                ("reversed", reversed_order),
            ):
                messages = judge_messages(
                    judge,
                    roles,
                    sheet,
                    evidence,
                    arguments,
                    prompts,
                    order=order,
                )
                jobs.append(
                    (
                        judge.id,
                        label,
                        _one_call(
                            client=client,
                            model=model,
                            messages=messages,
                            call_settings=call_settings,
                            evidence_numbers=evidence_numbers,
                            key=settings.api_key,
                            semaphore=semaphore,
                        ),
                    )
                )
        results = await asyncio.gather(*(job[2] for job in jobs))
        grouped: dict[str, dict[str, Any]] = {
            judge.id: {} for judge in roles.judges
        }
        for (judge_id, label, _), result in zip(jobs, results, strict=True):
            grouped[judge_id][label] = result
        judges_output = [
            {
                "judge_id": judge.id,
                "judge_name": judge.name,
                "official_verdict": official_verdicts[judge.id],
                "same_order": grouped[judge.id]["same_order"],
                "reversed": grouped[judge.id]["reversed"],
            }
            for judge in roles.judges
        ]
        output = {
            "run_id": run.id,
            "version": run.version,
            "judges": judges_output,
        }
    except OrderTestError as exc:
        print(str(exc), file=stderr)
        return 1
    try:
        args.out.write_text(
            json.dumps(output, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        print(f"Could not write the order-test file: {exc}", file=stderr)
        return 1
    for entry in judges_output:
        line = (
            f"{entry['judge_id']}: official {entry['official_verdict']} | "
            f"same order {_outcome_label(entry['same_order'])} | "
            f"reversed {_outcome_label(entry['reversed'])}"
        )
        print(line, file=stdout)
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return asyncio.run(run_command(args))


if __name__ == "__main__":
    raise SystemExit(main())
