"""Run the Tribunal once from the command line and write the run as JSON.

    uv run --env-file .env python tools/run_once.py --version 1 --out run.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import secrets
import sys
from pathlib import Path
from typing import Any

from tribunal.model_client import ModelClient
from tribunal.runs import Run, RunRegister
from tribunal.settings import Settings, SettingsError, load_settings
from tribunal.workflow import StartRefused, Workflow


def _role_seconds(run: Run, role_id: str) -> str:
    entries = [item for item in run.attempts if item.role == role_id]
    if not entries:
        return "-"
    times = [
        (item.start, item.end)
        for item in entries
        if item.start is not None and item.end is not None
    ]
    if len(times) != len(entries):
        return "unknown"
    first = min(start for start, _ in times)
    last = max(end for _, end in times)
    return f"{last - first:.2f}"


def _role_tokens(run: Run, role_id: str) -> str:
    entries = [item for item in run.attempts if item.role == role_id]
    if not entries:
        return "-"
    total = 0
    for item in entries:
        if item.tokens_in is None or item.tokens_out is None:
            return "unknown"
        total += item.tokens_in + item.tokens_out
    return str(total)


def table_rows(run: Run) -> list[tuple[str, str, str, str, str]]:
    """Role, model, outcomes of each attempt, seconds, tokens."""
    role_models = run.snapshot.get("role_models", {})
    rows: list[tuple[str, str, str, str, str]] = []
    for role_id in run.roles:
        outcomes = [
            item.outcome for item in run.attempts if item.role == role_id
        ]
        rows.append(
            (
                role_id,
                str(role_models.get(role_id, "")),
                ", ".join(outcomes) if outcomes else "-",
                _role_seconds(run, role_id),
                _role_tokens(run, role_id),
            )
        )
    return rows


def format_table(run: Run) -> str:
    headers = ("role", "model", "outcome of each attempt", "seconds", "tokens")
    rows = table_rows(run)
    widths = [
        max(len(headers[index]), *(len(row[index]) for row in rows))
        if rows
        else len(headers[index])
        for index in range(len(headers))
    ]
    lines = ["  ".join(headers[i].ljust(widths[i]) for i in range(len(headers)))]
    lines.append("  ".join("-" * widths[i] for i in range(len(headers))))
    for row in rows:
        lines.append("  ".join(row[i].ljust(widths[i]) for i in range(len(headers))))
    return "\n".join(lines)


def _sheet_bytes(path: Path) -> bytes:
    return path.read_bytes()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", type=int, required=True, help="1 or 2")
    parser.add_argument("--out", type=Path, required=True, help="file to write")
    parser.add_argument(
        "--sheet", type=Path, default=None, help="optional edited sheet JSON"
    )
    return parser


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

    if args.sheet is not None:
        try:
            sheet: str | bytes = _sheet_bytes(args.sheet)
        except OSError as exc:
            print(f"Could not read the sheet file: {exc}", file=stderr)
            return 1
    else:
        if not settings.cases:
            print("Settings error: no cases are loaded", file=stderr)
            return 1
        sheet = settings.cases[0].sheet

    def show_change(run: Run, role_id: str) -> None:
        entry = run.roles[role_id]
        if entry.failure_reason:
            print(
                f"{role_id}: {entry.state} - {entry.failure_reason}",
                file=stdout,
                flush=True,
            )
        else:
            print(f"{role_id}: {entry.state}", file=stdout, flush=True)

    workflow = Workflow(
        settings,
        client,
        register=RunRegister(),
        on_change=show_change,
        logger=logging.getLogger("tribunal"),
    )
    try:
        run = await workflow.start(sheet, args.version, secrets.token_urlsafe(16))
    except StartRefused as exc:
        print(exc.message, file=stderr)
        return 1
    await workflow.wait(run.id)
    print(f"run {run.id}: {run.state}", file=stdout, flush=True)

    try:
        args.out.write_text(
            json.dumps(run.to_dict(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        print(f"Could not write the run file: {exc}", file=stderr)
        return 1
    print(format_table(run), file=stdout)
    return 0


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    args = build_parser().parse_args(argv)
    return asyncio.run(run_command(args))


if __name__ == "__main__":
    raise SystemExit(main())
