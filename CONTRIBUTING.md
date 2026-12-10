# Contributing to Code Slop

Thanks for helping. Code Slop holds itself to the standard it measures: keep
changes small, simple and tested.

## Setup

Requirements: Python 3.11+, [uv](https://docs.astral.sh/uv/), Node.js 22+.

```bash
uv sync                      # Python workspace (engine + API) and dev tools
uv run pytest                # Python tests
uv run ruff check .          # lint
cd apps/web && npm install && npm test
```

## Adding a rule

1. Pick the next free ID (`CS0xx`) and the dimension it affects.
2. Add a function decorated with `@rule(...)` in the matching module under
   `packages/engine/src/codeslop_engine/rules/`.
3. Prefer silence to false positives: return nothing when the claim cannot be proven.
4. Add at least one positive and one negative test to `tests/unit/test_rules.py`.
5. Document it in `docs/rules.md`, and in `docs/scoring.md` if it feeds a new dimension.

## Ground rules

* No hardcoded or fake analysis results anywhere, including the UI.
* No analysis logic outside `packages/engine`. The CLI and API call the engine.
* Never present a heuristic as a certainty, and never label code as AI-generated.
* New dependencies need a reason in the pull request description.
