<div align="center">

# Code Slop

**Your code works. But is it good?**

Code Slop finds the bloat, dead code and hidden O(n²) loops in your code,
explains why they matter, and fixes the safe ones for you.
Python · JavaScript · TypeScript · C · C++ · Java · Go

[![CI](https://github.com/Dominati0/code-slop/actions/workflows/ci.yml/badge.svg)](https://github.com/Dominati0/code-slop/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/Dominati0/code-slop?sort=semver)](https://github.com/Dominati0/code-slop/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab.svg)](https://www.python.org/)
[![Try it in your browser](https://img.shields.io/badge/try%20it-in%20your%20browser-black.svg)](https://dominati0.github.io/code-slop/)

[**Try it online**](https://dominati0.github.io/code-slop/) ·
[Install](#install) ·
[Usage](#usage) ·
[Docs](#documentation) ·
[🇮🇩 Panduan Bahasa Indonesia](docs/panduan.md)

<img src="docs/images/web-analyzer.png" alt="The Code Slop web app analyzing a C file: quality score 49.3, seven dimension bars and six findings next to the code" width="900">

</div>

## Why

Code that runs is not the same as code that is good. Code Slop reads your code
(it never runs it) and points at the parts that are longer, slower or riskier
than they need to be: unused variables, unreachable lines, `strlen()` in a loop
condition, a list scanned on every iteration, an `if/else` that only returns
`true` or `false`, a bare `except:`, five levels of nesting.

* **64 rules, seven quality dimensions, one 0–100 score.** Every point deducted is traced to a finding. [How the score works](docs/scoring.md)
* **Honest Big-O.** Time and space complexity are estimated only when the code proves it, and reported as `unknown` with a reason otherwise.
* **Fixes you can trust.** `--fix` repairs what can be repaired safely, shows a diff first, and `--prove` measures the speedup.
* **Built for learning.** `--learn` explains the idea behind each finding and gives you an exercise, in English or Bahasa Indonesia. `--watch` re-checks on every save, and `--record` tracks your score over time.
* **No AI needed, nothing uploaded.** Static analysis works offline without an API key. The web version runs entirely in your browser.

## Install

You need [git](https://git-scm.com/) and [uv](https://docs.astral.sh/uv/getting-started/installation/)
(uv downloads Python 3.11+ for you).

```bash
git clone https://github.com/Dominati0/code-slop.git ~/code-slop
cd ~/code-slop && uv sync
echo "alias codeslop='uv run --project ~/code-slop codeslop'" >> ~/.zshrc   # ~/.bashrc on Linux
source ~/.zshrc
codeslop analyze examples/sloppy.py
```

Windows, step-by-step setup and troubleshooting: [docs/panduan.md](docs/panduan.md#2-memasang-code-slop-di-laptop-teman-dari-nol)
(in Indonesian). Don't want to install anything? Use the [web version](https://dominati0.github.io/code-slop/).

## Usage

```bash
codeslop analyze main.py                # score, functions, findings
codeslop analyze main.c --show-code     # your code with ▶ on lines to fix and ✓ on what is done right
codeslop analyze main.c --explain       # evidence, rationale and the fix for each finding
codeslop analyze main.c --fix           # repair what is safe to repair (diff first; --yes to write)
codeslop analyze main.c --fix --prove   # ...and measure the original against the fixed version
codeslop analyze main.c --learn --lang id   # learning mode with exercises, in Bahasa Indonesia
codeslop analyze main.c --watch         # analyse again every time you save
codeslop analyze main.c --html report.html  # a shareable one-page HTML report
codeslop analyze main.c --record --tag lab-3 && codeslop history   # track your score over time
codeslop bench slow.c --against fast.c  # measure two versions in a sandbox (Python, C, C++)
codeslop analyze src/ --format json     # JSON for tooling
codeslop analyze src/ --fail-under 80   # quality gate for CI
```

### See what to fix, right in your code

`--show-code` marks every line that needs fixing with **▶**, explains it underneath,
and marks good practice with **✓**:

<img src="docs/images/terminal-show-code.svg" alt="Terminal output of codeslop analyze --show-code: annotated C code with ▶ markers, findings and fixes under each line, and a ✓ on a function that is done right" width="800">

### Fix it, then prove it

`--fix` applies only the fixes that keep the program's behaviour, and `--prove`
runs both versions on the same input:

<img src="docs/images/terminal-fix-prove.svg" alt="Terminal output of codeslop analyze --fix --prove: a diff that moves strlen out of the loop, the score going from 96.4 to 99.3, and a measured speedup of about 20x with the same output" width="800">

Try it yourself with `examples/count_spaces.c` and a large input:
`python3 -c "print('abc ' * 25000)" > big.txt`. What `--fix` repairs and when it refuses: [docs/fixes.md](docs/fixes.md).
Every option, exit code and the JSON shape: [apps/cli/README.md](apps/cli/README.md).

## Other ways to use it

| Where | What you get |
|-------|--------------|
| [**In the browser**](https://dominati0.github.io/code-slop/) | Paste or upload code and get the full report. The engine runs in your browser through WebAssembly: your code never leaves the page. |
| [**VS Code**](apps/vscode/README.md) | The same ▶ and ✓ marks in the gutter, findings as squiggles, safe fixes as quick fixes. |
| **Python library** | `from codeslop_engine import analyze` — see below. |
| [**Web app + API**](docs/deploy.md) | Self-host with Docker, on Render's free plan, or on GitHub Pages. Includes the Optimization Lab, optional AI explanations and sandboxed benchmarks. |

```python
from codeslop_engine import analyze

report = analyze(open("main.py").read(), filename="main.py")
print(report.score.overall, [f.rule_id for f in report.findings])
```

A full JSON report is in [examples/sloppy.report.json](examples/sloppy.report.json).

Run the web app locally (two terminals):

```bash
uv run uvicorn codeslop_api.main:app --reload     # API on :8000, reference at /api/docs
cd apps/web && npm install && npm run dev         # web app on http://localhost:5173
```

### Optional AI and benchmarks

The API can use Claude or any OpenAI-compatible model (including local models
through Ollama or LM Studio) to explain findings and propose rewrites. The AI
receives the engine's findings, its claims are checked against them, and code is
sent only after you agree. See [docs/ai.md](docs/ai.md).
`codeslop bench` measures two versions of a Python function, or two whole C/C++
programs, in a sandboxed, resource-limited process. See [docs/benchmarking.md](docs/benchmarking.md).

## Teaching it what slop looks like

The [slop corpus](tests/fixtures/slop-corpus/README.md) is a set of annotated
examples of the code coding assistants tend to write, each with why it is slop,
a clean rewrite, and how Code Slop detects it. Patterns that can be told apart
from legitimate code became rules (CS031–CS043 and CS064–CS066, checked against
about 25,000 real-world files, and CS064–CS066 against another 19,000 with
`benchmarks/real_world.py`). The rest are [AI-style signals](docs/ai-style.md): a
heuristic reported with every analysis, never a claim of authorship and never
part of the score.

## Documentation

| Guide | |
|-------|---|
| [Panduan pemula (Bahasa Indonesia)](docs/panduan.md) | Install from zero, daily use, reading the report, FAQ |
| [Languages](docs/languages.md) | What is checked in Python, JavaScript, TypeScript, C, C++, Java and Go |
| [Rules](docs/rules.md) | Every rule with examples |
| [Scoring](docs/scoring.md) | How the 0–100 score is computed |
| [Automatic fixes](docs/fixes.md) | What `--fix` and `--prove` do |
| [CLI reference](apps/cli/README.md) | Every option, `--watch`, HTML reports, score history, exit codes, JSON |
| [Done right](docs/strengths.md) | The good practices Code Slop recognises in C and C++ |
| [AI-style signals](docs/ai-style.md) | Stylistic heuristics, not authorship claims |
| [AI](docs/ai.md) · [Benchmarking](docs/benchmarking.md) · [Security](docs/security.md) | Optional features and how they are kept safe |
| [Deploy](docs/deploy.md) · [Architecture](docs/architecture.md) | Hosting and how the code is organised |

## Roadmap

| Phase | Scope | Status |
|-------|-------|--------|
| 1 | Foundation: monorepo, engine package, API, web shell, tests, CI | done |
| 2 | Python static analysis: parsing, complexity, redundancy, findings, scoring | done |
| 3 | CLI: `codeslop analyze`, terminal reports, JSON output | done |
| 4 | Web app: landing page, Monaco analyzer, dashboard, reports | done |
| 5 | AI integration: provider adapter, explanations, optimization proposals | done |
| 6 | Benchmarking: sandboxed runtime and memory comparison | done |
| 7 | Release v0.1.0 | done |
| 8 | JavaScript, TypeScript, C and C++ through Tree-sitter (v0.2.0) | done |
| 9 | Java and Go, C lab rules, `--fix`, `--prove`, `--learn`, `--watch`, HTML reports, VS Code extension, in-browser web app (v0.3.0) | done |

Next: the Optimization Lab, AI features and benchmarks for the new languages,
and publishing to PyPI. Release notes: [CHANGELOG.md](CHANGELOG.md).

## Principles

* Never fake results. Every number in a report is computed from your code.
* Heuristics are labelled as heuristics, with confidence.
* AI-style pattern detection is a separate, uncertain assessment of stylistic
  signals, never a claim about authorship and never part of the quality score.
* AI output is checked by the engine and labelled; static analysis never needs it.
* Your code is never executed by the analyzer. Benchmarks run it only on request, in a sandboxed process.

## Contributing

Bug reports, false positives and new rule ideas are all welcome. Start with
[CONTRIBUTING.md](CONTRIBUTING.md), then [open an issue](https://github.com/Dominati0/code-slop/issues/new/choose).

```bash
uv run pytest            # engine + API tests
uv run ruff check .      # lint
cd apps/web && npm test  # web tests
```

## License

[MIT](LICENSE) © 2026 Axel

<div align="center"><i>Less code. Less complexity. Better engineering.</i></div>
