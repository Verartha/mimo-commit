"""
commitsage CLI.

Usage:
    commitsage              # generate, preview, then prompt to commit
    commitsage --auto       # generate and commit immediately, no prompt
    commitsage --dry-run    # generate and print only, never commit
    commitsage --diff FILE  # use a diff from a file instead of staged changes
    commitsage --json       # emit JSON, never commit
    commitsage --version
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from rich.console import Console
from rich.panel import Panel

from commitsage import __version__
from commitsage.generator import generate
from commitsage.git_utils import (
    GitError,
    get_diff_stat,
    get_recent_commits,
    get_staged_diff,
    is_repo,
    truncate_diff,
)
from commitsage.mimo_client import MiMoClient, MiMoError


def _load_dotenv() -> None:
    for candidate in (Path.cwd() / ".env", Path(__file__).parent.parent / ".env"):
        if not candidate.is_file():
            continue
        for line in candidate.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
        break


def _read_diff_source(args: argparse.Namespace) -> tuple[str, int, int, int]:
    if args.diff:
        path = Path(args.diff)
        if not path.is_file():
            raise GitError(f"Diff file not found: {path}")
        return path.read_text(), 0, 0, 0

    if not is_repo():
        raise GitError("not inside a git repository (run from a repo root)")

    diff = get_staged_diff()
    if not diff.strip():
        raise GitError(
            "No staged changes. Stage files first with `git add` or pass --diff FILE."
        )
    stat = get_diff_stat(staged=True)
    return diff, stat.files_changed, stat.insertions, stat.deletions


def _git_commit(message: str) -> int:
    """Invoke `git commit -m` with the generated message."""
    proc = subprocess.run(
        ["git", "commit", "-m", message],
        capture_output=True,
        text=True,
    )
    sys.stdout.write(proc.stdout)
    sys.stderr.write(proc.stderr)
    return proc.returncode


def _confirm(prompt: str) -> bool:
    try:
        ans = input(prompt).strip().lower()
    except (EOFError, KeyboardInterrupt):
        return False
    return ans in ("y", "yes")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="commitsage",
        description="AI-powered conventional commit generator (powered by Xiaomi MiMo).",
    )
    parser.add_argument("--version", action="version", version=f"commitsage {__version__}")
    parser.add_argument("--auto", action="store_true", help="Commit immediately without prompting")
    parser.add_argument("--dry-run", action="store_true", help="Print message only, never commit")
    parser.add_argument("--json", action="store_true", help="Emit raw JSON, never commit")
    parser.add_argument("--diff", help="Read diff from FILE instead of staged changes")
    parser.add_argument("--no-color", action="store_true", help="Disable colored output")
    parser.add_argument(
        "--no-style-hint",
        action="store_true",
        help="Skip passing recent commit subjects to MiMo as style hints",
    )

    args = parser.parse_args(argv)
    _load_dotenv()
    console = Console(no_color=args.no_color)

    try:
        diff, files_changed, insertions, deletions = _read_diff_source(args)
    except GitError as exc:
        console.print(f"[red]error:[/] {exc}")
        return 2

    diff = truncate_diff(diff)

    recent: list[str] = []
    if not args.no_style_hint and not args.diff:
        try:
            recent = get_recent_commits(n=5)
        except GitError:
            recent = []

    console.print("[dim]→ asking MiMo to draft commit message ...[/]")
    try:
        msg = generate(
            diff=diff,
            files_changed=files_changed,
            insertions=insertions,
            deletions=deletions,
            recent_commits=recent,
            client=MiMoClient.from_env(),
        )
    except MiMoError as exc:
        console.print(f"[red]MiMo error:[/] {exc}")
        return 2

    if args.json:
        sys.stdout.write(json.dumps(msg.to_dict(), indent=2) + "\n")
        return 0

    rendered = msg.to_conventional()
    console.print(
        Panel(
            rendered,
            title=f"[bold]commitsage[/]   draft   [dim]({msg.type}{'!' if msg.breaking else ''})[/]",
            border_style="cyan",
        )
    )
    if msg.reasoning:
        console.print(f"[dim]reasoning: {msg.reasoning}[/]")
    console.print(
        f"[dim]model={msg.model}  prompt={msg.usage['prompt_tokens']}  "
        f"completion={msg.usage['completion_tokens']}  "
        f"total={msg.usage['total_tokens']} tokens[/]\n"
    )

    if args.dry_run or args.diff:
        return 0

    if args.auto or _confirm("Commit with this message? [y/N]: "):
        return _git_commit(rendered)

    console.print("[yellow]aborted.[/] Nothing committed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
