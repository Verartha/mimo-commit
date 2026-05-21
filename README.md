# mimo-commit

> AI-powered Conventional Commits generator.
> Powered by **Xiaomi MiMo** long-chain reasoning.

[![Built with MiMo](https://img.shields.io/badge/Built%20with-Xiaomi%20MiMo-FF6900)](https://platform.xiaomimimo.com/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

---

## Why this exists

Most developers either skip writing meaningful commit messages or ship one-liners like `update`, `fix bug`, `wip`. Existing AI commit tools either hand the diff to a small model with no rubric (output is bland) or use a giant model with no constraints (output is verbose and creative-fictional).

**mimo-commit** delegates the *judgement* part of writing a commit to **MiMo** — what type, what scope, what's worth mentioning, what's breaking — while keeping the *mechanical* parts (reading the diff, invoking git) in code.

You get:

- A Conventional Commits message (`feat(auth): ...`)
- An explicit reasoning trace from the model
- Optional one-shot commit (`--auto`) or interactive preview

## Why MiMo?

Generating a good commit is a **multi-step structured reasoning task**:

1. Read every hunk of the diff.
2. Group hunks by intent (one feature spread across files? one bugfix in one file? renames in many?).
3. Pick the dominant change type from a closed vocabulary.
4. Decide whether the change is breaking.
5. Compress the why into one imperative sentence.

MiMo's **mimo-v2.5-pro** is well-suited to exactly this: stepwise classification with a closed output schema, JSON-mode emission, and a prompt small enough for a single round-trip.

The model is a **drop-in dependency**, not optional — without MiMo, this tool produces no message.

| Capability used | Where |
|---|---|
| Structured stepwise reasoning | 6-step rubric in system prompt |
| JSON-mode output | `response_format={"type": "json_object"}` |
| Closed-vocabulary classification | type ∈ {feat, fix, docs, ...} |
| Style transfer | recent commit subjects passed as hints |

## Install

```bash
git clone https://github.com/Verartha/mimo-commit.git
cd mimo-commit
python -m venv .venv && source .venv/bin/activate
pip install -e .
cp .env.example .env
# put your MiMo API key in .env
```

Get a MiMo API key (free credit on signup) at <https://platform.xiaomimimo.com/>.

## Use it

```bash
# Stage some changes
git add -p

# Interactive: preview, then prompt y/N to commit
mimo-commit

# One-shot: generate and commit, no prompt
mimo-commit --auto

# Preview only, never commit
mimo-commit --dry-run

# Pipe-friendly JSON
mimo-commit --json | jq .

# Generate from a saved diff file (e.g. for CI)
git diff > /tmp/d.patch
mimo-commit --diff /tmp/d.patch --dry-run
```

Sample preview:

```
╭─ mimo-commit   draft   (feat) ─────────────────────────────╮
│ feat(cli): add --json output mode for pipe-friendly use     │
│                                                             │
│ - Emit raw generator output as JSON, suppress rich panels.  │
│ - Skip git commit invocation in JSON mode.                  │
│ - Keep --dry-run as the human-readable preview path.        │
╰─────────────────────────────────────────────────────────────╯
reasoning: New CLI flag is a user-visible feature so feat is the right type;
           scope=cli matches the file touched.
model=mimo-v2.5-pro  prompt=842  completion=187  total=1029 tokens

Commit with this message? [y/N]:
```

## How it works

```
   ┌──────────────────────────────────────────┐
   │       Stage your changes (git add)       │
   └────────────────────┬─────────────────────┘
                        │
   ┌────────────────────▼─────────────────────┐
   │       git_utils: read diff + stat +      │
   │       last 5 commit subjects (style)     │
   └────────────────────┬─────────────────────┘
                        │  diff + meta
   ┌────────────────────▼─────────────────────┐
   │     Xiaomi MiMo (mimo-v2.5-pro)          │
   │  6-step rubric → JSON: type, scope,      │
   │  subject, body_lines, breaking, reasoning│
   └────────────────────┬─────────────────────┘
                        │  JSON
   ┌────────────────────▼─────────────────────┐
   │     CLI renders Conventional Commits     │
   │     header + body, then prompts to       │
   │     `git commit -m`.                     │
   └──────────────────────────────────────────┘
```

The split is deliberate: deterministic steps stay in code, judgement stays in the model. This keeps the model focused (no diff parsing, no shell calls) and the reasoning auditable (the JSON includes the model's own one-sentence justification).

## Project layout

```
mimo-commit/
├── mimo_commit/
│   ├── cli.py            # argparse entry point + Rich rendering + git commit
│   ├── git_utils.py      # subprocess wrapper for git diff/stat/log
│   ├── generator.py      # MiMo system prompt + JSON parser + render
│   ├── mimo_client.py    # tiny OpenAI-compatible MiMo wrapper
│   └── __init__.py
├── tests/                # offline unit tests (no network)
├── pyproject.toml
├── LICENSE (MIT)
└── README.md
```

Total: ~600 LOC of Python, two runtime deps (`httpx`, `rich`).

## Run the tests

```bash
pip install -e ".[dev]"
pytest -v
```

All tests run offline. No MiMo API key required to run them.

## Roadmap

- [ ] `--ammend` mode: pull current commit message, suggest a refinement
- [ ] `prepare-commit-msg` git hook installer (`mimo-commit install-hook`)
- [ ] Multi-language subject lines (zh / id / en)
- [ ] Repo-level config (`.mimo-commit.toml`) for type vocabulary, max subject length, scope whitelist
- [ ] Token-budgeted streaming for very large diffs

## License

MIT — see `LICENSE`.

## Acknowledgements

Built on the **Xiaomi MiMo Open Platform**. Submitted as part of the Xiaomi MiMo Orbit 100 Trillion Token Creator Incentive Program.
