"""Refuse staged secrets and files that must never be committed.

Run with ``--staged`` in the pre-commit hook to check the staged files, or
``--all`` in CI to check every file in the repository.  A finding reports the
path and line number only, never the matched text.
"""

from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(
    subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
)

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[bytes]], ...] = (
    ("API key", re.compile(rb"sk-[A-Za-z0-9_-]{20,}")),
    ("Google API key", re.compile(rb"AIza[0-9A-Za-z_-]{30,}")),
    (
        "GitHub token",
        re.compile(rb"(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"),
    ),
    ("Slack token", re.compile(rb"xox[baprs]-[A-Za-z0-9-]{10,}")),
    ("AWS access key", re.compile(rb"AKIA[0-9A-Z]{16}")),
    ("Stripe live key", re.compile(rb"[rs]k_live_[0-9A-Za-z]{16,}")),
    ("Hugging Face token", re.compile(rb"hf_[A-Za-z0-9]{20,}")),
    (
        "private key block",
        re.compile(rb"-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----"),
    ),
    ("bearer token", re.compile(rb"Bearer\s+[A-Za-z0-9._~+/-]{20,}")),
    (
        "named secret assignment",
        re.compile(
            rb"(?i)(?:api[_-]?key|secret[_-]?key|access[_-]?token|"
            rb"auth[_-]?token|client[_-]?secret)\s*[:=]\s*['\"]?"
            rb"[A-Za-z0-9_./+-]{16,}"
        ),
    ),
)


def _git(*args: str) -> bytes:
    return subprocess.run(
        ["git", *args],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
    ).stdout


def _paths(mode: str) -> list[str]:
    if mode == "staged":
        raw = _git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z")
    else:
        raw = _git("ls-files", "-z", "--cached", "--others", "--exclude-standard")
    return [item.decode("utf-8", errors="surrogateescape") for item in raw.split(b"\0") if item]


def _content(mode: str, relative: str) -> bytes:
    if mode == "staged":
        return _git("show", f":{relative}")
    return (REPO_ROOT / relative).read_bytes()


def _is_env_file(relative: str) -> bool:
    name = Path(relative).name
    return name == ".env" or (name.startswith(".env.") and name != ".env.example")


def _secret_name(line: bytes) -> str | None:
    for name, pattern in SECRET_PATTERNS:
        if pattern.search(line):
            return name
    return None


def check(mode: str) -> list[str]:
    problems: list[str] = []
    for relative in _paths(mode):
        if _is_env_file(relative):
            problems.append(f"{relative}: a .env file must not be committed")
            continue
        for number, line in enumerate(_content(mode, relative).splitlines(), start=1):
            name = _secret_name(line)
            if name is not None:
                problems.append(
                    f"{relative}:{number}: line looks like an API key ({name})"
                )
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--staged", action="store_const", dest="mode", const="staged")
    group.add_argument("--all", action="store_const", dest="mode", const="all")
    args = parser.parse_args()
    problems = check(args.mode)
    for problem in problems:
        print(problem)
    if problems:
        print("Refusing commit: remove the secret or .env file from the changes.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
