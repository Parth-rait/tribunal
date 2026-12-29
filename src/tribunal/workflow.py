"""One run from start to finish: order, retries, time limits and states."""

from __future__ import annotations

import asyncio
import logging
import math
import os
import random
import subprocess
import time
from collections import deque
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

from .cases import available_cases
from .contracts import (
    AdvocateArgument,
    ChargeSheet,
    MalformedAnswer,
    SheetError,
    parse_answer,
    parse_charge_sheet,
)
from .evidence import Event, number_evidence
from .model_client import AttemptRecord, ModelClient
from .prompts import Prompts, advocate_messages, judge_messages
from .roles import Advocate, Judge, Roles
from .runs import MAX_MALFORMED_CHARS, AttemptEntry, Run, RunRegister
from .settings import Settings, SettingsError
from .versions import CallSettings, ResolvedVersion, VersionsError

MIN_CREDIT_DOLLARS = 0.25
MAX_RUNS_PER_DAY = 30
RUN_WINDOW_SECONDS = 24 * 60 * 60
BUSY_DELAYS: tuple[float, ...] = (5.0, 10.0, 20.0, 30.0, 45.0)
MAX_BUSY_RETRIES = 5
MAX_BUSY_WAIT_SECONDS = 60.0
MAX_JITTER_SECONDS = 3.0
RUN_TIME_LIMIT_SECONDS = 600.0
APP_LOGGER_NAME = "tribunal"

TIME_LIMIT_ROLE_REASON = (
    "The run reached its time limit before this role finished."
)
TIME_LIMIT_NOT_RUN_REASON = (
    "Not run: the run reached its time limit before this role's turn came."
)
NOT_RUN_AFTER_ADVOCATE_REASON = (
    "Not run: no judge is called unless all four advocates have succeeded."
)
CRASH_ROLE_REASON = "The run stopped because of an unexpected error."
CRASH_NOT_RUN_REASON = "Not run: the run stopped before this role's turn came."


class StartRefused(Exception):
    """A run cannot start. The message is a sentence for the reader."""

    def __init__(self, message: str) -> None:
        if not isinstance(message, str) or not message.strip():
            raise ValueError("a refusal needs a sentence for the reader")
        super().__init__(message)
        self.message = message


class SheetRefused(StartRefused):
    """The charge sheet is not valid."""


class UnknownCaseRefused(StartRefused):
    """The case ID is not on the fixed list."""


class UnknownVersionRefused(StartRefused):
    """The version number is not offered."""


class RunWorkingRefused(StartRefused):
    """Another run is already working."""


class NotEnoughCreditRefused(StartRefused):
    """The credit left on the key is below the minimum for a run."""


class CreditNotKnownRefused(StartRefused):
    """The app could not find out how much credit is left."""


class TooManyRunsRefused(StartRefused):
    """The runs of the last 24 hours are used up."""


def detect_commit(root: Path) -> str | None:
    """The commit the app was built from, from the host or the local repository."""
    for name in ("RENDER_GIT_COMMIT", "GIT_COMMIT", "SOURCE_VERSION"):
        value = os.environ.get(name)
        if isinstance(value, str) and value.strip():
            return value.strip()
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    commit = result.stdout.strip()
    return commit if result.returncode == 0 and commit else None


def build_snapshot(
    *,
    version: ResolvedVersion,
    sheet: ChargeSheet,
    events: Sequence[Event],
    roles: Roles,
    prompts: Prompts,
    role_models: Mapping[str, str],
    commit: str | None,
) -> dict[str, Any]:
    """Everything a run keeps as it was at its start (LOG-4)."""
    profiles = {advocate.id: advocate.profile for advocate in roles.advocates}
    profiles.update({judge.id: judge.profile for judge in roles.judges})
    return {
        "version": version.number,
        "sheet": sheet.model_dump(mode="json"),
        "approved_events": [
            {
                "id": event.id,
                "episode": event.episode,
                "source": event.source,
                "text": event.text,
                "jon_knew": event.jon_knew,
                "approved": True,
            }
            for event in events
            if event.approved
        ],
        "profiles": profiles,
        "prompts": {
            "rules": prompts.rules,
            "advocate": prompts.advocate,
            "judge": prompts.judge,
        },
        "call_settings": asdict(version.call_settings),
        "role_models": {role_id: role_models[role_id] for role_id in roles.role_ids},
        "commit": commit,
    }


def _redact(text: str, key: str) -> str:
    if key and key in text:
        return text.replace(key, "[redacted]")
    return text


def _one_line(value: Any) -> str:
    text = "None" if value is None else str(value)
    for character in ("\r", "\n", "\t"):
        text = text.replace(character, " ")
    return text


class Workflow:
    """Runs the 7 roles on one role-to-model list; it never asks which version."""

    def __init__(
        self,
        settings: Settings,
        client: ModelClient,
        *,
        register: RunRegister | None = None,
        busy_delays: Sequence[float] = BUSY_DELAYS,
        max_busy_retries: int = MAX_BUSY_RETRIES,
        max_busy_wait_seconds: float = MAX_BUSY_WAIT_SECONDS,
        jitter_seconds: float = MAX_JITTER_SECONDS,
        run_time_limit_seconds: float = RUN_TIME_LIMIT_SECONDS,
        min_credit_dollars: float = MIN_CREDIT_DOLLARS,
        max_runs_per_day: int = MAX_RUNS_PER_DAY,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], Awaitable[Any]] = asyncio.sleep,
        uniform: Callable[[float, float], float] = random.uniform,
        commit: str | None = None,
        logger: logging.Logger | None = None,
        on_change: Callable[[Run, str], None] | None = None,
    ) -> None:
        if not isinstance(settings, Settings):
            raise TypeError("settings must be a Settings")
        if not isinstance(client, ModelClient):
            raise TypeError("client must be a ModelClient")
        if run_time_limit_seconds <= 0:
            raise ValueError("run_time_limit_seconds must be above 0")
        if (
            type(min_credit_dollars) not in (int, float)
            or not math.isfinite(min_credit_dollars)
            or min_credit_dollars < 0
        ):
            raise ValueError(
                "min_credit_dollars must be a finite number that is not negative"
            )
        if type(max_runs_per_day) is not int or max_runs_per_day < 0:
            raise ValueError("max_runs_per_day must not be negative")
        if max_busy_retries < 0:
            raise ValueError("max_busy_retries must not be negative")
        if max_busy_retries and not busy_delays:
            raise ValueError("busy_delays must not be empty when busy retries are allowed")
        if max_busy_wait_seconds < 0 or jitter_seconds < 0:
            raise ValueError("waiting limits must not be negative")
        self.settings = settings
        self.client = client
        self.register = register if register is not None else RunRegister()
        self.busy_delays = tuple(float(delay) for delay in busy_delays)
        self.max_busy_retries = max_busy_retries
        self.max_busy_wait_seconds = float(max_busy_wait_seconds)
        self.jitter_seconds = float(jitter_seconds)
        self.run_time_limit_seconds = float(run_time_limit_seconds)
        self.min_credit_dollars = float(min_credit_dollars)
        self.max_runs_per_day = max_runs_per_day
        self._recent_starts: deque[float] = deque()
        self._clock = clock
        self._sleep = sleep
        self._uniform = uniform
        self._commit = detect_commit(settings.root) if commit is None else commit
        self._logger = logger if logger is not None else logging.getLogger(
            APP_LOGGER_NAME
        )
        self._on_change = on_change
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._advocate_ids = tuple(
            advocate.id for advocate in settings.roles.advocates
        )
        self._judge_ids = tuple(judge.id for judge in settings.roles.judges)

    def _now(self) -> float:
        return float(self._clock())

    def _notify(self, run: Run, role_id: str) -> None:
        if self._on_change is not None:
            self._on_change(run, role_id)

    def _check_sheet(self, sheet: str | bytes | ChargeSheet) -> ChargeSheet:
        if isinstance(sheet, ChargeSheet):
            return sheet
        if isinstance(sheet, (str, bytes)):
            try:
                return parse_charge_sheet(sheet)
            except SheetError as exc:
                raise SheetRefused(f"The charge sheet was refused: {exc}.") from exc
        raise SheetRefused(
            "The charge sheet was refused: it must be JSON text or bytes."
        )

    def _check_case(self, case_id: str) -> tuple[Event, ...]:
        if case_id not in available_cases():
            known = ", ".join(available_cases())
            raise UnknownCaseRefused(
                f"The case {case_id!r} is not one of the cases this app holds "
                f"({known}), so no run was started."
            )
        try:
            loaded = self.settings.case(case_id)
        except SettingsError as exc:
            raise UnknownCaseRefused(
                f"The case {case_id!r} is not one of the cases this app holds, "
                "so no run was started."
            ) from exc
        return tuple(event for event in loaded.events if event.approved)

    def _check_version(self, version: int) -> ResolvedVersion:
        if type(version) is not int:
            raise UnknownVersionRefused(
                f"Version {version!r} is not a version this app offers, so no "
                "run was started."
            )
        try:
            return self.settings.versions.resolve(version)
        except VersionsError as exc:
            raise UnknownVersionRefused(
                f"Version {version!r} is not a version this app offers, so no "
                "run was started."
            ) from exc

    async def _credit_left(self) -> float | None:
        try:
            value = await self.client.credit_left()
        except Exception:
            return None
        if type(value) not in (int, float):
            return None
        number = float(value)
        if not math.isfinite(number):
            return None
        if number < 0:
            return 0.0
        return number

    def _prune_starts(self, now: float) -> None:
        cutoff = now - RUN_WINDOW_SECONDS
        while self._recent_starts and self._recent_starts[0] <= cutoff:
            self._recent_starts.popleft()

    async def start(
        self,
        sheet: str | bytes | ChargeSheet,
        version: int,
        start_token: str,
    ) -> Run:
        """Gate 1: check everything, then create and start one run (LIM-3, LIM-4)."""
        if not isinstance(start_token, str) or not start_token.strip():
            raise ValueError("start_token must be non-blank text")
        async with self.register.exclusive():
            existing = self.register.find_by_token(start_token)
            if existing is not None:
                return existing
            checked_sheet = self._check_sheet(sheet)
            events = self._check_case(checked_sheet.case_id)
            resolved = self._check_version(version)
            if self.register.working() is not None:
                raise RunWorkingRefused(
                    "Another run is working now. Please wait for it to finish, "
                    "then try again."
                )
            now = self._now()
            self._prune_starts(now)
            if len(self._recent_starts) >= self.max_runs_per_day:
                raise TooManyRunsRefused(
                    f"The {self.max_runs_per_day} hearings of the last 24 hours "
                    "are used up. Please come back later, or read the saved "
                    "example."
                )
            remaining = await self._credit_left()
            if remaining is None:
                raise CreditNotKnownRefused(
                    "The app could not check how much credit is left, so no run "
                    "was started. Please try again in a few minutes, or read the "
                    "saved example."
                )
            if remaining < self.min_credit_dollars:
                raise NotEnoughCreditRefused(
                    "The credit for new hearings is used up, so no run was "
                    "started. You can still read the saved example."
                )
            snapshot = build_snapshot(
                version=resolved,
                sheet=checked_sheet,
                events=events,
                roles=self.settings.roles,
                prompts=self.settings.prompts,
                role_models=resolved.role_models,
                commit=self._commit,
            )
            run = Run.create(
                version=resolved.number,
                snapshot=snapshot,
                role_ids=self.settings.roles.role_ids,
                now=now,
            )
            self.register.add(run, start_token)
            self._recent_starts.append(now)
            task = asyncio.create_task(self._run(run))
            self._tasks[run.id] = task
            task.add_done_callback(
                lambda _task, run_id=run.id: self._tasks.pop(run_id, None)
            )
            return run

    async def wait(self, run_id: str) -> None:
        """Wait until the background work of a run has stopped."""
        task = self._tasks.get(run_id)
        if task is not None:
            await task

    def _role_entry(self, run: Run, role_id: str) -> None:
        self._notify(run, role_id)

    # ---- the run ----

    async def _run(self, run: Run) -> None:
        role_models = dict(run.snapshot["role_models"])
        call_settings = CallSettings(**run.snapshot["call_settings"])
        try:
            async with asyncio.timeout(self.run_time_limit_seconds):
                await self._execute(run, role_models, call_settings)
        except TimeoutError:
            self._expire(run)
        except asyncio.CancelledError:
            self._interrupt(run)
            raise
        except Exception as exc:
            self._crash(run, exc)
        finally:
            if run.finished_at is None:
                self._crash(run, None)

    def _mark_working(self, run: Run, role_id: str) -> None:
        run.mark_role_working(role_id, self._now())
        self._role_entry(run, role_id)

    def _mark_done(self, run: Run, role_id: str, answer: Mapping[str, Any]) -> None:
        run.mark_role_done(role_id, answer, self._now())
        self._role_entry(run, role_id)

    def _mark_failed(self, run: Run, role_id: str, reason: str) -> None:
        safe_reason = _redact(reason, self.settings.api_key)
        run.mark_role_failed(role_id, safe_reason, self._now())
        self._role_entry(run, role_id)

    def _mark_not_run(self, run: Run, role_id: str, reason: str) -> None:
        safe_reason = _redact(reason, self.settings.api_key)
        run.mark_role_not_run(role_id, safe_reason, self._now())
        self._role_entry(run, role_id)

    def _final_state(self, run: Run) -> str:
        if any(run.roles[role_id].state != "done" for role_id in self._advocate_ids):
            return "failed"
        judge_done = sum(
            1 for role_id in self._judge_ids if run.roles[role_id].state == "done"
        )
        if judge_done == len(self._judge_ids):
            return "complete"
        if judge_done == 0:
            return "failed"
        return "incomplete"

    def _finish(self, run: Run) -> None:
        run.state = self._final_state(run)
        run.finished_at = self._now()

    def _finish_unfinished(
        self, run: Run, *, working_reason: str, waiting_reason: str
    ) -> None:
        for role_id, entry in run.roles.items():
            if entry.state == "working":
                self._mark_failed(run, role_id, working_reason)
            elif entry.state == "waiting":
                self._mark_not_run(run, role_id, waiting_reason)

    def _close_in_flight(self, run: Run, outcome: str | None) -> None:
        """Close or at least log attempts that were still sent when the run stopped."""
        now = self._now()
        for entry in run.attempts:
            if entry.outcome != "sent":
                continue
            if outcome is not None:
                entry.outcome = outcome
                entry.end = now
            self._log_attempt(entry)

    def _expire(self, run: Run) -> None:
        self._close_in_flight(run, "timeout")
        self._finish_unfinished(
            run,
            working_reason=TIME_LIMIT_ROLE_REASON,
            waiting_reason=TIME_LIMIT_NOT_RUN_REASON,
        )
        self._finish(run)

    def _crash(self, run: Run, exc: Exception | None) -> None:
        self._close_in_flight(run, None)
        self._finish_unfinished(
            run,
            working_reason=CRASH_ROLE_REASON,
            waiting_reason=CRASH_NOT_RUN_REASON,
        )
        run.state = "failed"
        run.finished_at = self._now()
        if exc is None:
            self._logger.error("run %s ended unexpectedly without an error", run.id)
        else:
            detail = _redact(_one_line(exc), self.settings.api_key)
            self._logger.error(
                "run %s crashed: %s: %s", run.id, type(exc).__name__, detail
            )

    def _interrupt(self, run: Run) -> None:
        self._finish_unfinished(
            run,
            working_reason="The run was stopped before it finished.",
            waiting_reason=CRASH_NOT_RUN_REASON,
        )
        run.state = "failed"
        run.finished_at = self._now()
        self._logger.error("run %s was stopped before it finished", run.id)

    async def _execute(
        self,
        run: Run,
        role_models: Mapping[str, str],
        call_settings: CallSettings,
    ) -> None:
        snapshot = run.snapshot
        sheet = ChargeSheet.model_validate(snapshot["sheet"])
        events = tuple(Event(**item) for item in snapshot["approved_events"])
        evidence = number_evidence(sheet.agreed_facts, events)
        evidence_numbers = frozenset(item.number for item in evidence)
        prompts = Prompts(**snapshot["prompts"])
        profiles = snapshot["profiles"]
        roles = Roles(
            advocates=tuple(
                Advocate(
                    role.id, role.name, role.side, profiles[role.id]
                )
                for role in self.settings.roles.advocates
            ),
            judges=tuple(
                Judge(role.id, role.name, profiles[role.id])
                for role in self.settings.roles.judges
            ),
        )

        await self._run_phase(
            run,
            [
                (
                    role.id,
                    "advocate",
                    role_models[role.id],
                    advocate_messages(role, sheet, evidence, prompts),
                )
                for role in roles.advocates
            ],
            call_settings,
            evidence_numbers,
        )

        if any(run.roles[role_id].state != "done" for role_id in self._advocate_ids):
            for role_id in self._judge_ids:
                self._mark_not_run(run, role_id, NOT_RUN_AFTER_ADVOCATE_REASON)
            self._finish(run)
            return

        arguments: dict[str, AdvocateArgument] = {}
        for role_id in self._advocate_ids:
            answer = run.roles[role_id].answer
            arguments[role_id] = AdvocateArgument.model_validate(answer)
        run.state = "judging"
        await self._run_phase(
            run,
            [
                (
                    role.id,
                    "judge",
                    role_models[role.id],
                    judge_messages(
                        role, roles, sheet, evidence, arguments, prompts
                    ),
                )
                for role in roles.judges
            ],
            call_settings,
            evidence_numbers,
        )
        self._finish(run)

    async def _run_phase(
        self,
        run: Run,
        specs: Sequence[tuple[str, str, str, list[dict[str, str]]]],
        call_settings: CallSettings,
        evidence_numbers: frozenset[str],
    ) -> None:
        tasks: list[asyncio.Task[None]] = []
        for role_id, kind, model, messages in specs:
            tasks.append(
                asyncio.create_task(
                    self._run_role(
                        run,
                        role_id=role_id,
                        kind=kind,
                        model=model,
                        messages=messages,
                        call_settings=call_settings,
                        evidence_numbers=evidence_numbers,
                    )
                )
            )
        try:
            await asyncio.gather(*tasks)
        except BaseException:
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            raise

    def _excerpt(self, raw_text: str | None) -> str | None:
        """The first 2,000 characters of a malformed answer, without the key."""
        if not isinstance(raw_text, str):
            return None
        redacted = _redact(raw_text, self.settings.api_key)
        return redacted[:MAX_MALFORMED_CHARS]

    def _log_attempt(self, entry: AttemptEntry) -> None:
        parts = [
            "attempt",
            f"role={_one_line(entry.role)}",
            f"attempt={entry.attempt}",
            f"call={entry.call}",
            f"outcome={_one_line(entry.outcome)}",
            f"model_asked={_one_line(entry.model_asked)}",
            f"model_reported={_one_line(entry.model_reported)}",
            f"company={_one_line(entry.company_reported)}",
            f"http_status={_one_line(entry.http_status)}",
            f"error_code={_one_line(entry.error_code)}",
            f"retry_after={_one_line(entry.retry_after_seconds)}",
            f"tokens_in={_one_line(entry.tokens_in)}",
            f"tokens_out={_one_line(entry.tokens_out)}",
            f"cost={_one_line(entry.cost)}",
            f"start={_one_line(entry.start)}",
            f"end={_one_line(entry.end)}",
            f"provider_error={_one_line(entry.provider_error)}",
        ]
        line = _redact(" ".join(parts), self.settings.api_key)
        self._logger.info("%s", line)

    def _busy_wait(self, busy_index: int, retry_after: float | None) -> float:
        delay = self.busy_delays[min(busy_index, len(self.busy_delays) - 1)]
        base = delay
        if retry_after is not None and retry_after > base:
            base = retry_after
        base = min(float(base), self.max_busy_wait_seconds)
        jitter = 0.0
        if self.jitter_seconds > 0:
            drawn = float(self._uniform(0.0, self.jitter_seconds))
            jitter = max(0.0, min(drawn, self.jitter_seconds))
        return base + jitter

    def _refused_reason(self, record: AttemptRecord) -> str:
        details: list[str] = []
        if record.http_status is not None:
            details.append(f"HTTP {record.http_status}")
        if record.error_code is not None:
            details.append(f"code {record.error_code}")
        prefix = f" ({', '.join(details)})" if details else ""
        if record.provider_error:
            return (
                f"The model provider refused the call{prefix}: "
                f"{record.provider_error}"
            )
        return f"The model provider refused the call{prefix}, with no reason given."

    def _failed_reason(
        self,
        outcome: str,
        *,
        attempts_done: int,
        detail: str | None,
    ) -> str:
        times = f"{attempts_done} attempts"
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
        if outcome == "malformed":
            suffix = f": {detail}" if detail else ""
            return f"The answer was not in the required form after {times}{suffix}."
        return f"The role failed after {times} ({outcome})."

    async def _run_role(
        self,
        run: Run,
        *,
        role_id: str,
        kind: str,
        model: str,
        messages: list[dict[str, str]],
        call_settings: CallSettings,
        evidence_numbers: frozenset[str],
    ) -> None:
        self._mark_working(run, role_id)
        deadline = run.started_at + self.run_time_limit_seconds
        attempt_slot = 1
        call_number = 0
        busy_retries = 0
        last_reason = "The role failed."
        while attempt_slot <= call_settings.attempts:
            if deadline - self._now() <= 0:
                self._mark_failed(run, role_id, TIME_LIMIT_ROLE_REASON)
                return
            call_number += 1
            entry = run.begin_attempt(
                role_id=role_id,
                attempt=attempt_slot,
                call=call_number,
                model_asked=model,
                start=self._now(),
            )
            raw_text, record = await self.client.call(
                model, messages, call_settings
            )
            excerpt: str | None = None
            outcome = record.outcome
            detail: str | None = None
            if outcome == "ok":
                try:
                    parsed = parse_answer(raw_text, kind, evidence_numbers)
                except MalformedAnswer as exc:
                    record = replace(record, outcome="malformed")
                    outcome = "malformed"
                    excerpt = self._excerpt(raw_text)
                    detail = str(exc)
                else:
                    entry.complete(record)
                    self._log_attempt(entry)
                    self._mark_done(run, role_id, parsed.model_dump(mode="json"))
                    return
            elif outcome == "malformed":
                excerpt = self._excerpt(raw_text)
                detail = "the answer was cut off or not valid JSON"

            entry.complete(record, raw_excerpt=excerpt)
            self._log_attempt(entry)

            if outcome == "busy":
                if busy_retries >= self.max_busy_retries:
                    self._mark_failed(
                        run,
                        role_id,
                        "The model provider was busy even after "
                        f"{self.max_busy_retries} retries, so this role failed "
                        "as busy.",
                    )
                    return
                wait = self._busy_wait(busy_retries, record.retry_after_seconds)
                remaining = deadline - self._now()
                if wait >= remaining:
                    self._mark_failed(
                        run,
                        role_id,
                        "The model provider was busy and the run's time limit "
                        "left no time to try again.",
                    )
                    return
                busy_retries += 1
                await self._sleep(wait)
                continue

            if outcome == "refused":
                self._mark_failed(run, role_id, self._refused_reason(record))
                return

            last_reason = self._failed_reason(
                outcome, attempts_done=attempt_slot, detail=detail
            )
            attempt_slot += 1

        self._mark_failed(run, role_id, last_reason)
