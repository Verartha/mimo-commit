"""Tests for git utility helpers."""

import subprocess
from pathlib import Path

import pytest

from mimo_commit.git_utils import (
    DiffStat,
    GitError,
    get_diff_stat,
    get_recent_commits,
    get_staged_diff,
    is_repo,
    truncate_diff,
)


@pytest.fixture
def temp_repo(tmp_path: Path) -> Path:
    """Create a tiny git repo with one staged change."""
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=tmp_path, check=True)

    (tmp_path / "hello.py").write_text("print('hello')\n")
    subprocess.run(["git", "add", "hello.py"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "commit", "-q", "-m", "init: add hello.py"], cwd=tmp_path, check=True
    )

    (tmp_path / "hello.py").write_text("print('hello, world')\n")
    subprocess.run(["git", "add", "hello.py"], cwd=tmp_path, check=True)
    return tmp_path


def test_is_repo_true(temp_repo: Path) -> None:
    assert is_repo(cwd=temp_repo) is True


def test_is_repo_false(tmp_path: Path) -> None:
    assert is_repo(cwd=tmp_path) is False


def test_get_staged_diff(temp_repo: Path) -> None:
    diff = get_staged_diff(cwd=temp_repo)
    assert "hello.py" in diff
    assert "hello, world" in diff


def test_get_diff_stat_counts(temp_repo: Path) -> None:
    stat = get_diff_stat(staged=True, cwd=temp_repo)
    assert isinstance(stat, DiffStat)
    assert stat.files_changed == 1
    assert "hello.py" in stat.files


def test_get_recent_commits(temp_repo: Path) -> None:
    commits = get_recent_commits(n=5, cwd=temp_repo)
    assert any("init" in c for c in commits)


def test_truncate_diff_under_limit() -> None:
    diff = "small diff"
    assert truncate_diff(diff, max_chars=100) == diff


def test_truncate_diff_over_limit() -> None:
    diff = "x" * 5000
    out = truncate_diff(diff, max_chars=1000)
    assert len(out) <= 1100  # truncation marker adds a small footer
    assert "truncated" in out


def test_get_staged_diff_outside_repo_raises(tmp_path: Path) -> None:
    with pytest.raises(GitError):
        get_staged_diff(cwd=tmp_path)
