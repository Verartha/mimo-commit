"""
Git utilities — wraps `git` subprocess calls.
Pure stdlib. No heavy GitPython dep needed for this scope.
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


class GitError(RuntimeError):
    pass


@dataclass(frozen=True)
class DiffStat:
    files_changed: int
    insertions: int
    deletions: int
    files: list[str]


def _ensure_git() -> None:
    if not shutil.which("git"):
        raise GitError("git executable not found on PATH")


def _run(args: list[str], cwd: Path | None = None) -> str:
    _ensure_git()
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError as exc:
        raise GitError(f"git not found: {exc}") from exc

    if result.returncode != 0:
        stderr = result.stderr.strip() or result.stdout.strip()
        raise GitError(f"git {' '.join(args)} failed: {stderr}")
    return result.stdout


def is_repo(cwd: Path | None = None) -> bool:
    try:
        _run(["rev-parse", "--git-dir"], cwd=cwd)
        return True
    except GitError:
        return False


def get_staged_diff(cwd: Path | None = None) -> str:
    """Return the diff of currently staged changes."""
    return _run(["diff", "--cached", "--no-color"], cwd=cwd)


def get_unstaged_diff(cwd: Path | None = None) -> str:
    return _run(["diff", "--no-color"], cwd=cwd)


def get_diff_stat(staged: bool = True, cwd: Path | None = None) -> DiffStat:
    """Parse `git diff --stat` for a quick summary."""
    args = ["diff", "--stat", "--no-color"]
    if staged:
        args.insert(1, "--cached")
    raw = _run(args, cwd=cwd).strip()
    if not raw:
        return DiffStat(0, 0, 0, [])

    lines = raw.splitlines()
    summary = lines[-1]
    files = []
    for line in lines[:-1]:
        if "|" in line:
            files.append(line.split("|", 1)[0].strip())

    insertions, deletions = 0, 0
    parts = [p.strip() for p in summary.split(",")]
    files_changed = 0
    for p in parts:
        if "file" in p:
            files_changed = int(p.split()[0])
        elif "insertion" in p:
            insertions = int(p.split()[0])
        elif "deletion" in p:
            deletions = int(p.split()[0])

    return DiffStat(
        files_changed=files_changed,
        insertions=insertions,
        deletions=deletions,
        files=files,
    )


def get_recent_commits(n: int = 5, cwd: Path | None = None) -> list[str]:
    """Recent commit subjects — used as style hints for MiMo."""
    out = _run(["log", f"-{n}", "--pretty=format:%s"], cwd=cwd)
    return [line for line in out.splitlines() if line.strip()]


def truncate_diff(diff: str, max_chars: int = 12000) -> str:
    """Token-budget hygiene. Most useful diffs fit under 12K chars."""
    if len(diff) <= max_chars:
        return diff
    head = diff[: max_chars - 200]
    return head + f"\n\n... [diff truncated, original size {len(diff)} chars]"
