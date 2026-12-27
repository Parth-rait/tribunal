"""A run and its record, in memory; a register keeps the last 20 runs."""

from __future__ import annotations

import asyncio
import copy
import json
import secrets
from collections import OrderedDict
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from dataclasses import asdict, dataclass, field
from typing import Any

from .model_client import OUTCOMES, AttemptRecord

RUN_STATES = ("arguing", "judging", "complete", "incomplete", "failed")
WORKING_RUN_STATES = frozenset({"arguing", "judging"})
ROLE_STATES = ("waiting", "working", "done", "failed", "not run")
ATTEMPT_STATES = ("sent", *OUTCOMES)
MAX_RUNS_KEPT = 20
MAX_MALFORMED_CHARS = 2000

RunIdFactory = secrets.token_urlsafe


@dataclass
class AttemptEntry:
    """One call to a model: entered before it is sent, completed afterwards."""

    role: str
    attempt: int
    call: int
    model_asked: str | None
    model_reported: str | None = None
    company_reported: str | None = None
    request_id: str | None = None
    tokens_in: int | None = None
    tokens_out: int | None = None
    cost: float | None = None
    start: float | None = None
    end: float | None = None
    outcome: str = "sent"
    http_status: int | None = None
    error_code: int | str | None = None
    retry_after_seconds: float | None = None
    provider_error: str | None = None
    raw_excerpt: str | None = None

    def complete(
        self, record: AttemptRecord, *, raw_excerpt: str | None = None
    ) -> None:
        """Complete this entry from the model client's record."""
        self.model_asked = record.model_asked
        self.model_reported = record.model_reported
        self.company_reported = record.company_reported
        self.request_id = record.request_id
        self.tokens_in = record.tokens_in
        self.tokens_out = record.tokens_out
        self.cost = record.cost
        self.start = record.start
        self.end = record.end
        self.outcome = record.outcome
        self.http_status = record.http_status
        self.error_code = record.error_code
        self.retry_after_seconds = record.retry_after_seconds
        self.provider_error = record.provider_error
        self.raw_excerpt = raw_excerpt

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> AttemptEntry:
        if not isinstance(data, Mapping):
            raise TypeError("an attempt must be a JSON object")
        return cls(
            role=data["role"],
            attempt=data["attempt"],
            call=data["call"],
            model_asked=data.get("model_asked"),
            model_reported=data.get("model_reported"),
            company_reported=data.get("company_reported"),
            request_id=data.get("request_id"),
            tokens_in=data.get("tokens_in"),
            tokens_out=data.get("tokens_out"),
            cost=data.get("cost"),
            start=data.get("start"),
            end=data.get("end"),
            outcome=data["outcome"],
            http_status=data.get("http_status"),
            error_code=data.get("error_code"),
            retry_after_seconds=data.get("retry_after_seconds"),
            provider_error=data.get("provider_error"),
            raw_excerpt=data.get("raw_excerpt"),
        )


@dataclass
class RoleEntry:
    """One role's output in a run."""

    role: str
    state: str = "waiting"
    answer: dict[str, Any] | None = None
    failure_reason: str | None = None
    changed_at: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "state": self.state,
            "answer": copy.deepcopy(self.answer),
            "failure_reason": self.failure_reason,
            "changed_at": self.changed_at,
        }

    @classmethod
    def from_dict(cls, role: str, data: Mapping[str, Any]) -> RoleEntry:
        if not isinstance(data, Mapping):
            raise TypeError("a role entry must be a JSON object")
        state = data["state"]
        if state not in ROLE_STATES:
            raise ValueError(f"unknown role state: {state!r}")
        answer = data.get("answer")
        return cls(
            role=role,
            state=state,
            answer=None if answer is None else copy.deepcopy(dict(answer)),
            failure_reason=data.get("failure_reason"),
            changed_at=float(data["changed_at"]),
        )


@dataclass
class Run:
    """Everything one run holds, in memory and as one JSON file."""

    id: str
    version: int
    state: str
    snapshot: dict[str, Any]
    roles: dict[str, RoleEntry]
    attempts: list[AttemptEntry] = field(default_factory=list)
    started_at: float = 0.0
    finished_at: float | None = None

    @classmethod
    def create(
        cls,
        *,
        version: int,
        snapshot: Mapping[str, Any],
        role_ids: tuple[str, ...] | list[str],
        now: float,
        run_id: str | None = None,
        id_factory: Any = None,
    ) -> Run:
        if run_id is None:
            factory = RunIdFactory if id_factory is None else id_factory
            run_id = factory(32)
        roles = {
            role_id: RoleEntry(role=role_id, state="waiting", changed_at=now)
            for role_id in role_ids
        }
        return cls(
            id=run_id,
            version=version,
            state="arguing",
            snapshot=copy.deepcopy(dict(snapshot)),
            roles=roles,
            attempts=[],
            started_at=now,
            finished_at=None,
        )

    def _role(self, role_id: str) -> RoleEntry:
        entry = self.roles.get(role_id)
        if entry is None:
            raise KeyError(f"unknown role in run: {role_id!r}")
        return entry

    def mark_role_working(self, role_id: str, now: float) -> None:
        entry = self._role(role_id)
        entry.state = "working"
        entry.answer = None
        entry.failure_reason = None
        entry.changed_at = now

    def mark_role_done(
        self, role_id: str, answer: Mapping[str, Any], now: float
    ) -> None:
        entry = self._role(role_id)
        entry.state = "done"
        entry.answer = copy.deepcopy(dict(answer))
        entry.failure_reason = None
        entry.changed_at = now

    def mark_role_failed(self, role_id: str, reason: str, now: float) -> None:
        entry = self._role(role_id)
        entry.state = "failed"
        entry.answer = None
        entry.failure_reason = reason
        entry.changed_at = now

    def mark_role_not_run(self, role_id: str, reason: str, now: float) -> None:
        entry = self._role(role_id)
        entry.state = "not run"
        entry.answer = None
        entry.failure_reason = reason
        entry.changed_at = now

    def begin_attempt(
        self,
        *,
        role_id: str,
        attempt: int,
        call: int,
        model_asked: str,
        start: float,
    ) -> AttemptEntry:
        """Enter an attempt in the record before it is sent (LOG-1)."""
        self._role(role_id)
        if attempt not in (1, 2):
            raise ValueError("attempt must be 1 or 2")
        entry = AttemptEntry(
            role=role_id,
            attempt=attempt,
            call=call,
            model_asked=model_asked,
            start=start,
            outcome="sent",
        )
        self.attempts.append(entry)
        return entry

    @property
    def cost(self) -> float | None:
        if any(item.cost is None for item in self.attempts):
            return None
        return float(sum(item.cost for item in self.attempts if item.cost is not None))

    @property
    def tokens_in(self) -> int | None:
        if any(item.tokens_in is None for item in self.attempts):
            return None
        return sum(item.tokens_in for item in self.attempts if item.tokens_in is not None)

    @property
    def tokens_out(self) -> int | None:
        if any(item.tokens_out is None for item in self.attempts):
            return None
        return sum(
            item.tokens_out for item in self.attempts if item.tokens_out is not None
        )

    @property
    def tokens(self) -> int | None:
        tokens_in = self.tokens_in
        tokens_out = self.tokens_out
        if tokens_in is None or tokens_out is None:
            return None
        return tokens_in + tokens_out

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "version": self.version,
            "state": self.state,
            "snapshot": copy.deepcopy(self.snapshot),
            "roles": {
                role_id: entry.to_dict() for role_id, entry in self.roles.items()
            },
            "attempts": [item.to_dict() for item in self.attempts],
            "started_at": self.started_at,
            "finished_at": self.finished_at,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | str | bytes) -> Run:
        if isinstance(data, (str, bytes)):
            data = json.loads(data)
        if not isinstance(data, Mapping):
            raise TypeError("a run must be a JSON object")
        state = data["state"]
        if state not in RUN_STATES:
            raise ValueError(f"unknown run state: {state!r}")
        raw_roles = data["roles"]
        if not isinstance(raw_roles, Mapping):
            raise TypeError("run roles must be a JSON object")
        roles = {
            str(role_id): RoleEntry.from_dict(str(role_id), entry)
            for role_id, entry in raw_roles.items()
        }
        raw_attempts = data.get("attempts", [])
        if not isinstance(raw_attempts, list):
            raise TypeError("run attempts must be a JSON list")
        attempts = [AttemptEntry.from_dict(item) for item in raw_attempts]
        for item in attempts:
            if item.outcome not in ATTEMPT_STATES:
                raise ValueError(f"unknown attempt outcome: {item.outcome!r}")
        snapshot = data.get("snapshot", {})
        if not isinstance(snapshot, Mapping):
            raise TypeError("run snapshot must be a JSON object")
        return cls(
            id=str(data["id"]),
            version=int(data["version"]),
            state=state,
            snapshot=copy.deepcopy(dict(snapshot)),
            roles=roles,
            attempts=attempts,
            started_at=float(data.get("started_at", 0.0)),
            finished_at=(
                None
                if data.get("finished_at") is None
                else float(data["finished_at"])
            ),
        )

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, text: str | bytes) -> Run:
        return cls.from_dict(text)


class RunRegister:
    """The last runs in memory: one working at a time, same token gives one run."""

    def __init__(self, max_runs: int = MAX_RUNS_KEPT) -> None:
        if type(max_runs) is not int or max_runs < 1:
            raise ValueError("max_runs must be a positive integer")
        self._max_runs = max_runs
        self._runs: OrderedDict[str, Run] = OrderedDict()
        self._by_token: dict[str, str] = {}
        self._lock = asyncio.Lock()

    @property
    def max_runs(self) -> int:
        return self._max_runs

    def __len__(self) -> int:
        return len(self._runs)

    @property
    def runs(self) -> tuple[Run, ...]:
        return tuple(self._runs.values())

    def get(self, run_id: str) -> Run | None:
        return self._runs.get(run_id)

    def find_by_token(self, start_token: str) -> Run | None:
        run_id = self._by_token.get(start_token)
        if run_id is None:
            return None
        return self._runs.get(run_id)

    def working(self) -> Run | None:
        for run in self._runs.values():
            if run.state in WORKING_RUN_STATES:
                return run
        return None

    def add(self, run: Run, start_token: str | None = None) -> Run:
        existing = self.find_by_token(start_token) if start_token is not None else None
        if existing is not None:
            return existing
        if run.id in self._runs:
            raise ValueError(f"run {run.id!r} is already in the register")
        self._runs[run.id] = run
        if start_token is not None:
            self._by_token[start_token] = run.id
        while len(self._runs) > self._max_runs:
            old_id, _ = self._runs.popitem(last=False)
            stale_tokens = [
                token for token, run_id in self._by_token.items() if run_id == old_id
            ]
            for token in stale_tokens:
                del self._by_token[token]
        return run

    @asynccontextmanager
    async def exclusive(self) -> AsyncIterator[None]:
        async with self._lock:
            yield
