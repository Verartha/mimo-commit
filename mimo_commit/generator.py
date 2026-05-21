"""
Commit message generator.

Takes a git diff + (optional) recent commit subjects for style hints,
asks MiMo to reason through the change and produce a Conventional
Commits message in structured JSON.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from mimo_commit.mimo_client import MiMoClient, MiMoError, MiMoResponse


SYSTEM_PROMPT = """You are an expert software engineer who writes precise,
Conventional Commits style commit messages from git diffs.

Reason through these steps before writing the message:

  1. Read the diff. Identify which files changed and what they do.
  2. Classify the dominant change type. One of:
     feat, fix, docs, style, refactor, perf, test, build, ci, chore.
  3. If a single subsystem dominates the change, derive a short scope
     (lowercase, one word, e.g. "auth", "router", "cli", "deps").
     Otherwise omit the scope.
  4. Write the subject line: "<type>(<scope>): <imperative summary>".
     - imperative mood ("add", not "added" / "adds")
     - <= 72 chars total
     - no trailing period
  5. Write a body that explains WHY the change exists and what user-visible
     impact it has. 1-3 short bullet points, each <= 100 chars.
     Skip the body when the diff is trivial (one-line typo fix, etc.).
  6. Mark "breaking" = true if the change removes/renames public API,
     changes behavior in a backwards-incompatible way, or alters
     storage/wire format. Otherwise false.

Output JSON only. Schema:

{
  "type": "<one of feat|fix|docs|style|refactor|perf|test|build|ci|chore>",
  "scope": "<optional short scope, or empty string>",
  "subject": "<imperative summary, no type prefix, no period>",
  "body_lines": [ "<line 1>", "<line 2>", ... ],
  "breaking": <true|false>,
  "reasoning": "<one sentence on why you chose this type/scope>"
}

Rules:
- Output JSON only, no prose around it.
- If the diff is empty, return type="chore" and subject="empty diff".
- Never invent file names. Only reference files actually present in the diff.
"""


@dataclass
class CommitMessage:
    type: str
    scope: str
    subject: str
    body_lines: list[str]
    breaking: bool
    reasoning: str
    raw_response: str
    usage: dict[str, int]
    model: str

    def to_conventional(self) -> str:
        """Render as a Conventional Commits formatted string."""
        scope_part = f"({self.scope})" if self.scope else ""
        bang = "!" if self.breaking else ""
        header = f"{self.type}{scope_part}{bang}: {self.subject}"
        if not self.body_lines:
            return header
        body = "\n".join(f"- {line}" for line in self.body_lines)
        return f"{header}\n\n{body}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "scope": self.scope,
            "subject": self.subject,
            "body_lines": self.body_lines,
            "breaking": self.breaking,
            "reasoning": self.reasoning,
            "usage": self.usage,
            "model": self.model,
        }


def _build_user_prompt(
    diff: str,
    files_changed: int,
    insertions: int,
    deletions: int,
    recent_commits: list[str] | None = None,
) -> str:
    style_hint = ""
    if recent_commits:
        joined = "\n".join(f"  - {c}" for c in recent_commits)
        style_hint = (
            "\nRecent commit subjects from this repo (match the style if reasonable):\n"
            f"{joined}\n"
        )

    return (
        f"Stats: {files_changed} files changed, "
        f"+{insertions} / -{deletions} lines.\n"
        f"{style_hint}\n"
        f"Diff:\n```\n{diff}\n```\n\n"
        f"Apply the 6-step reasoning chain and return the final JSON object."
    )


def _parse_json_loose(text: str) -> dict[str, Any]:
    s = text.strip()
    if s.startswith("```"):
        s = s.strip("`")
        s = s.split("\n", 1)[1] if "\n" in s else s
        s = s.rsplit("```", 1)[0] if "```" in s else s
    start = s.find("{")
    end = s.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError(f"No JSON object found in model output: {text[:200]}")
    return json.loads(s[start : end + 1])


def generate(
    diff: str,
    *,
    files_changed: int = 0,
    insertions: int = 0,
    deletions: int = 0,
    recent_commits: list[str] | None = None,
    client: MiMoClient | None = None,
) -> CommitMessage:
    client = client or MiMoClient.from_env()
    user_prompt = _build_user_prompt(
        diff=diff,
        files_changed=files_changed,
        insertions=insertions,
        deletions=deletions,
        recent_commits=recent_commits,
    )
    resp: MiMoResponse = client.complete(
        system=SYSTEM_PROMPT,
        user=user_prompt,
        temperature=0.2,
        max_tokens=1024,
        response_format="json_object",
    )

    try:
        parsed = _parse_json_loose(resp.content)
    except (ValueError, json.JSONDecodeError) as exc:
        raise MiMoError(f"MiMo returned non-JSON output: {exc}") from exc

    return CommitMessage(
        type=str(parsed.get("type", "chore")).lower(),
        scope=str(parsed.get("scope", "") or ""),
        subject=str(parsed.get("subject", "")).rstrip("."),
        body_lines=[str(b) for b in parsed.get("body_lines", []) if b],
        breaking=bool(parsed.get("breaking", False)),
        reasoning=str(parsed.get("reasoning", "")),
        raw_response=resp.content,
        usage={
            "prompt_tokens": resp.prompt_tokens,
            "completion_tokens": resp.completion_tokens,
            "total_tokens": resp.total_tokens,
        },
        model=resp.model,
    )
