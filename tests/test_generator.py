"""Tests for the commit message generator (offline — no MiMo calls)."""

import pytest

from mimo_commit.generator import CommitMessage, _parse_json_loose


def test_parses_clean_json() -> None:
    text = '{"type": "feat", "scope": "auth", "subject": "add login"}'
    parsed = _parse_json_loose(text)
    assert parsed["type"] == "feat"


def test_strips_code_fences() -> None:
    text = '```json\n{"type": "fix", "subject": "patch crash"}\n```'
    parsed = _parse_json_loose(text)
    assert parsed["type"] == "fix"


def test_finds_object_in_surrounding_prose() -> None:
    text = 'Here you go:\n{"type": "docs", "subject": "update README"}\nDone.'
    assert _parse_json_loose(text)["type"] == "docs"


def test_raises_on_no_object() -> None:
    with pytest.raises(ValueError):
        _parse_json_loose("no json here at all")


def test_to_conventional_simple() -> None:
    msg = CommitMessage(
        type="feat",
        scope="auth",
        subject="add OAuth login",
        body_lines=[],
        breaking=False,
        reasoning="",
        raw_response="",
        usage={},
        model="mimo-v2.5-pro",
    )
    assert msg.to_conventional() == "feat(auth): add OAuth login"


def test_to_conventional_with_body() -> None:
    msg = CommitMessage(
        type="fix",
        scope="cli",
        subject="handle empty diff gracefully",
        body_lines=["Return early when staged diff is empty.", "Add unit test."],
        breaking=False,
        reasoning="",
        raw_response="",
        usage={},
        model="mimo-v2.5-pro",
    )
    out = msg.to_conventional()
    assert out.startswith("fix(cli): handle empty diff gracefully")
    assert "- Return early" in out
    assert "- Add unit test." in out


def test_to_conventional_breaking() -> None:
    msg = CommitMessage(
        type="refactor",
        scope="api",
        subject="rename get_user to fetch_user",
        body_lines=[],
        breaking=True,
        reasoning="",
        raw_response="",
        usage={},
        model="mimo-v2.5-pro",
    )
    assert msg.to_conventional() == "refactor(api)!: rename get_user to fetch_user"


def test_to_conventional_no_scope() -> None:
    msg = CommitMessage(
        type="chore",
        scope="",
        subject="bump deps",
        body_lines=[],
        breaking=False,
        reasoning="",
        raw_response="",
        usage={},
        model="mimo-v2.5-pro",
    )
    assert msg.to_conventional() == "chore: bump deps"
