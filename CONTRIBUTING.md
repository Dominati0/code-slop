# Contributing to Code Slop

Thanks for helping. Code Slop holds itself to the standard it measures: keep
changes small, simple and tested. Issues and pull requests in English or
Bahasa Indonesia are both welcome.

## Ways to help

* **Report a wrong finding.** A rule that fires on good code, or misses real
  slop, is the most useful report there is. Use the
  [wrong finding](https://github.com/Dominati0/code-slop/issues/new?template=false_positive.yml) form.
* **Report a bug** with the [bug report](https://github.com/Dominati0/code-slop/issues/new?template=bug_report.yml) form.
* **Suggest a rule** with the [rule idea](https://github.com/Dominati0/code-slop/issues/new?template=rule_idea.yml)
  form: an example of the slop, a clean rewrite, and when the same pattern is fine.
* **Improve the docs**, including the [Indonesian guide](docs/panduan.md).
* **Add a slop example** to the [slop corpus](tests/fixtures/slop-corpus/README.md).

## Setup

Requirements: Python 3.11+, [uv](https://docs.astral.sh/uv/), Node.js 22+ (only for the web app and VS Code extension).

```bash
git clone https://github.com/Dominati0/code-slop.git && cd code-slop
uv sync                      # Python workspace (engine, CLI, API, AI, bench) and dev tools
uv run pytest                # Python tests
uv run ruff check .          # lint
cd apps/web && npm install && npm test
```

## Where things live

| Path | What |
|------|------|
| `packages/engine` | The analysis engine: parsers, rules, metrics, complexity, scoring, fixes. All analysis logic lives here. |
| `apps/cli` | The `codeslop` command (terminal reports, `--fix`, `--learn`) |
| `services/api` | FastAPI service used by the web app |
| `apps/web` | React web app; `apps/web/engine` runs the engine in the browser for GitHub Pages |
| `apps/vscode` | VS Code extension |
| `packages/ai`, `packages/bench` | Optional AI features and the benchmark sandbox |
| `tests/` | Unit and integration tests, and the slop corpus under `tests/fixtures` |
| `docs/` | User and design documentation |

More detail: [docs/architecture.md](docs/architecture.md).

## Adding a rule

1. Pick the next free ID (`CS0xx`) and the dimension it affects.
2. Add a function decorated with `@rule(...)` in the matching module under
   `packages/engine/src/codeslop_engine/rules/`.
3. Prefer silence to false positives: return nothing when the claim cannot be proven.
4. Add at least one positive and one negative test under `tests/unit/` (for example `test_rules.py`,
   `test_js_rules.py` or `test_c_rules.py`).
5. Document it in `docs/rules.md`, and in `docs/scoring.md` if it feeds a new dimension.

## Pull requests

1. Fork the repo and create a branch from `main`.
2. Keep one change per pull request, with tests.
3. Make sure `uv run pytest`, `uv run ruff check .` and (for web changes) `npm test` pass. CI runs them too.
4. Fill in the pull request template.

## Ground rules

* No hardcoded or fake analysis results anywhere, including the UI.
* No analysis logic outside `packages/engine`. The CLI and API call the engine.
* Never present a heuristic as a certainty, and never label code as AI-generated.
* New dependencies need a reason in the pull request description.

Security problems: please follow [SECURITY.md](SECURITY.md) instead of opening an issue.
