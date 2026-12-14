# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.3.0] - 2026-12-14

Code Slop moves into the editor and the browser, adds Java and Go, learns to fix and teach, and scores honestly.

### Added
- **Java and Go.** `.java` and `.go` files are analysed with Tree-sitter (the new `codeslop-engine[java]` and
  `[go]` extras, installed by the CLI and API): metrics, Big-O estimates with the JDK's and Go's library costs
  (a new shared estimator, `treesitter/estimate.py`), 21 rules for Java and 18 for Go, and four new rules:
  CS060 `string-reference-comparison` and CS061 `print-stack-trace-handler` (Java), CS062 `defer-in-loop` and
  CS063 `errors-new-sprintf` (Go). Rules the compiler enforces are not ported. Checked on 5,613 Java and 1,413 Go
  files from eight projects. Nine new slop-corpus pairs, Java/Go exercises in `--learn` (English and
  Indonesian), and Java/Go in the web app (also the in-browser build), the API and the VS Code extension.
- **`codeslop bench` for C and C++ programs.** A `.c`/`.cpp` file is built once (`-O0`, `--opt` to change) and
  run on generated stdin of growing size (`n`, then the values) or on `--stdin` files, `--runs` times per size,
  under CPU, memory and time limits. Reports median time, the program's own peak memory, output equality with
  `--against`, and observed growth.
- **`analyze --watch`**: analyse again every time a file is saved, showing the score change; only saved files
  are re-analysed, and new files in a watched folder are picked up.
- **`analyze --html FILE`**: a self-contained, printable HTML report to share with a lecturer or lab assistant,
  in English or Indonesian (`--lang`), with an optional `--title`.
- **Score history**: `analyze --record [--tag NAME]` appends each file's score to `.codeslop/history.jsonl`;
  `codeslop history` shows first, last, best, change and a trend per file or per tag. The HTML report includes
  the trend.
- **C lab rules CS044–CS057** for the mistakes of programming-course lab work: array index out of bounds in
  counted loops and constants (1D and 2D), variables and counting arrays read before they have a value, `scanf`
  without `&` and `scanf` / `printf` format-type mismatches, `malloc` / `fopen` never released, returning the
  address of a local, `sizeof` of an array parameter, strings compared with `==`, `if (x = 5)`, integer division
  stored in a `double`, a stray `;` after `for (...)`, `case` without `break`, use after `free` and double free,
  `void main`, `fflush(stdin)`. `--fix` repairs CS046, CS050–CS053 and CS056; every rule has a `--learn` lesson
  in English and Indonesian. New strengths GP006 (resource released), GP007 (accumulator initialised) and GP008
  (pointer reset after `free`). Checked against 84 real lab files and TheAlgorithms C/C++, curl, Lua and jq.
- **More AI slop taught from the corpus.** Three rules: **CS064 `elided-code`** (all languages): comments standing in
  for code that was left out (`# ... existing code ...`, `// ... rest of the implementation`, `/* ... other
  methods ... */`), the trace of a generated snippet pasted in whole; **CS065 `placeholder-credential`** (all
  languages): `"your_api_key_here"`, `"<your token>"`, `"sk-xxxx"` where a secret belongs (form-field hints, docs,
  tests and examples excluded); **CS066 `redundant-length-guard`** (Python, JS/TS): `if len(xs) > 0:` around a loop
  over `xs`. Two AI-style signals: **AIS014** comments written to the reader of a tutorial ("feel free to adjust
  as needed") and **AIS015** "Example usage" blocks left in a module; **AIS013** now reads JavaScript/TypeScript
  `catch` blocks that log and return `null` / `[]`. Nine new slop/clean pairs (48 in all) and lessons in English
  and Indonesian for the new rules.
- **`benchmarks/real_world.py`**: runs the engine over directories of real code and counts how often each rule
  and signal fires, listing hits to read. CS064–CS066 were calibrated with it on 19,214 files from 18 projects:
  0, 1 and 25 hits, all genuine.
- **In-browser web app on GitHub Pages.** A static build (`npm run build:pages`) runs the unchanged engine in
  the browser: Python via Pyodide, JavaScript/TypeScript/C/C++ via web-tree-sitter through a small py-tree-sitter
  stand-in (`apps/web/engine/codeslop_browser.py`). No server, AI or benchmarks; code stays in the page. A Pages
  workflow deploys it from `main`, and CI runs the engine test suite through the bridge.
- **VS Code extension** (`apps/vscode`): ▶ and ✓ in the gutter as in `--show-code`, findings as diagnostics,
  `--fix` repairs as quick fixes (and "apply every safe fix"), score in the status bar, optional learning-mode
  hovers. It runs the `codeslop` CLI; `npm run package` builds the `.vsix`.
- **`--fix --prove`**: runs the original and the fixed code on the same input and reports the measured speedup and
  whether the output stayed the same (Python functions in the sandbox with generated inputs; C/C++ programs
  built with `-O0` on `--prove-input`). See `docs/fixes.md`.
- **Buffer sizes across functions** (C/C++): when a pointer parameter receives declared arrays at every call in
  the file, CS029 checks `scanf` widths and `fgets` / `snprintf` sizes inside the function against the smallest
  of them, CS028's suggestion names the right width, `--fix` can bound the read, and `strcpy(dst, src)` is no
  longer reported when `src` provably fits `dst`.
- **Learning mode, `codeslop analyze --learn`**: for each kind of finding, the concept behind the rule and a small
  exercise, answers at the end. Every rule (CS001–CS043) has a lesson in English and Bahasa Indonesia
  (`--lang en|id`). The lessons are in `codeslop_engine.lessons`; JSON reports get a `lessons` list.
- **`codeslop analyze --fix`**: repairs the findings whose fix is mechanical and safe (unbounded `scanf` /
  `gets` / `sprintf` / `strcpy` into declared arrays, oversized widths, `strlen` in loop conditions, `std::endl`
  in loops, NULL tests before `free`, unused includes and imports, bare `except:`, `sorted(xs)[0]`, redundant
  conversions). Shows a diff and writes only after confirmation or `--yes`; re-analyses (and for C/C++
  compiles) the result first. JSON output carries the edits. See `docs/fixes.md`.
- **Slop corpus** (`tests/fixtures/slop-corpus/`): 39 annotated slop/clean pairs in Python, JavaScript,
  TypeScript, C and C++, each with why it is slop, a clean rewrite and how Code Slop detects it; efficiency
  entries carry measurements. `benchmarks/slop_corpus.py` scores it and regenerates its README.
- Rules taught by the corpus, each checked against about 25,000 real-world files:
  - CS031 `placeholder-code` (all languages): comments admitting a function is a stand-in.
  - CS032 `useless-catch` (Python, JS/TS, C++): handlers that only rethrow.
  - CS033 `strlen-in-loop-condition` (C/C++), CS034 `list-as-queue` and CS035 `sort-for-min-max` (Python),
    CS036 `spread-accumulator` (JS/TS), CS037 `needless-copy` and CS038 `endl-in-loop` (C++).
  - CS039 `redundant-null-check` (C/C++), CS040 `unused-import` and CS041 `redundant-conversion` (Python).
  - CS042 `async-callback-not-awaited` (JS/TS: `forEach(async …)`, async Promise executors) and CS043
    `request-without-timeout` (Python `requests`).
  - CS023 `redundant-temporary` now also covers Python and JavaScript/TypeScript; CS008 also reports
    `list.count(x)` / `list.index(x)` in loops.
- **AI-style signals** (`ai_style` in every report, a table in the CLI, evidence for AI Explain): 13
  deterministic stylistic signals from the corpus, with a fixed disclaimer. A heuristic, never a claim of
  authorship and never part of the score. See `docs/ai-style.md`.
- C and C++ rules CS029 `buffer-size-mismatch` (a `scanf` width or `fgets` / `snprintf` size larger than the
  declared buffer, or `sizeof` of a pointer) and CS030 `unchecked-result` (a `malloc` / `fopen` / … result
  dereferenced before a NULL test, and `p = realloc(p, n)`): the weak side of strengths GP001–GP003.
- Strengths: reports list good practices verified from the file (`strengths` in the JSON report), never
  scored. First checks for C and C++: GP001 bounded `scanf` width that fits the buffer, GP002 `fgets` /
  `snprintf` sized to the buffer, GP003 checked `scanf` / `malloc` / `fopen` results, GP004 const pointer and
  const reference parameters, GP005 loops bounded by the array size. The CLI marks them with `✓` in
  `--show-code` / `--explain`, lists them under "Done right" and in `codeslop rules`. See `docs/strengths.md`.
- Rules for code that does nothing or does it the long way:
  - CS018 `single-iteration-loop`, CS019 `self-comparison`, CS020 `collapsible-if` and CS021 `banner-comments`
    for Python, JavaScript, TypeScript, C and C++.
  - C and C++ only: CS022 `redundant-assignment`, CS023 `redundant-temporary`, CS024 `loop-without-effect`,
    CS025 `unused-include` (C), CS026 `unused-definition`, CS027 `intermediate-buffer` and
    CS028 `unbounded-string-write` (`gets`, `sprintf`, `strcpy`/`strcat` from a non-literal, `scanf("%s")`).
  - `tests/fixtures/c/enterprise.c`, the file that scored 97.4, now scores 42.1 with 26 findings.
- Rules can be defined for some languages only (`rules.base.define`); `rules.SPECS` lists every rule.
- CLI `--show-code` (`-c`): an annotated listing of the analysed file in the terminal, with flagged lines marked by
  severity, rule ID, message and suggested fix, and functions with no findings ticked. Long files hide clean
  stretches unless `--full-code` is given. `--explain` includes the same listing before its per-finding panels.
- `Dockerfile` and Render Blueprint (`render.yaml`) to deploy the web app and API as one free web service, with AI and benchmarks off and rate limiting on. CI builds the image and checks it serves the app.

### Changed
- **Fewer false AI-style signals.** AIS007 (`await` in a loop) now counts only per-item requests in `for` loops,
  not polling or pagination in `while` loops, `for await` streams or pauses: 1,135 → 643 files on the calibration
  set. Overall, files raising any signal went from 12.5% to 10.5% despite the new signals.
- **The overall score is now the lower of the dimension average and an issue bound**, 100 minus the findings'
  points (severity × confidence) per 100 lines of code. Under the weighted average alone a file full of findings
  could still score well, because each dimension can only cost its weight's share: an AI-written "maximum slop"
  C file scored 97.4. Reports carry `score.dimension_average` and `score.issue_density`; the CLI and web report
  show which one set the score. Clean files still score 100; on 157 real-world C/C++ files the median is 93.9.
  See `docs/scoring.md`.
- CS001 in C also reports unused locals of struct, union, enum and typedef'd types (C types have no
  constructors). CS012 in C/C++ also reports `if (c) return 1; else return 0;`.

## [0.2.0] - 2026-12-10

JavaScript, TypeScript, C and C++ join Python.

### Added
- **JavaScript and TypeScript** static analysis (`.js`, `.mjs`, `.cjs`, `.jsx`, `.ts`, `.tsx`, `.mts`, `.cts`):
  - Parsed with Tree-sitter through the optional extra `codeslop-engine[javascript]`; the core engine stays
    dependency-free. Any ERROR or MISSING node is reported as a syntax error, never analysed from a guessed tree.
  - 12 of the 17 rules: CS001, CS002, CS004, CS005, CS007, CS008, CS009, CS011, CS012, CS015, CS016, CS017.
    The other five rest on Python semantics and are skipped (documented in `docs/rules.md`).
  - Same metrics and scoring as Python, and conservative Big-O estimates for time and space: counted
    `for` loops, `for...of`/`for...in`, iterating array methods (`map`, `filter`, `reduce`, …), `sort`, spreads,
    and same-file functions, methods and constructors. Array-versus-string methods (`includes`, `slice`, …)
    need the receiver's type (from a literal or a TypeScript annotation); `while` loops, unreadable bounds,
    recursion, invisible calls and nested data give `unknown` with the reason.
  - CLI: JS/TS files in `analyze` (directory walks skip `.min.js`, `.d.ts` and build folders), `--language` for
    stdin, and a languages column in `codeslop rules`.
  - API: `language` accepts `javascript` and `typescript`; `/methodology` lists the languages of every rule.
  - Web: working language selector, JS/TS upload, editor highlighting and examples per language.
- **C and C++** static analysis (`.c`, `.h`, `.cpp`, `.cc`, `.cxx`, `.c++`, `.hpp`, `.hh`, `.hxx`, `.h++`, `.ipp`):
  - Parsed with Tree-sitter through the optional extra `codeslop-engine[cpp]`, without the preprocessor. Files
    with a few spots the grammar cannot read (usually macros) are still analysed: the spots are listed as a
    limitation, rules skip them and the functions containing them get an unknown estimate. Files that are mostly
    unreadable are reported as syntax errors.
  - C: CS001, CS002, CS004, CS005, CS012, CS015, CS016. C++ adds CS008 (`std::find` on a vector in a loop),
    CS009 (index-only loops) and CS017 (empty `catch`). The rest are skipped, with reasons in `docs/rules.md`.
  - Same metrics and scoring, and conservative Big-O estimates using the specified costs of the C library and the
    C++ standard library (string functions, containers by declared type, algorithms), same-file functions,
    methods, constructors and lambdas, and file constants as loop bounds.
  - CLI, API and web: `c` and `cpp` languages, directory walks, upload, editor highlighting and examples.
- Big-O (JavaScript and C/C++): an inner loop bounded by an outer loop's index (`j = i + 1; j < n`) is now an
  O(n) upper bound per outer iteration instead of unknown.

### Changed
- `/compare`, `/explain` and `/optimize` answer 400 for non-Python code instead of analysing it as Python.

### Fixed
- CLI text reports no longer drop bracketed text such as `xs[i]` from finding messages (Rich markup).

## [0.1.0] - 2026-12-10

First release. Python is the only supported language.

### Added
- **Engine** (`codeslop-engine`, no dependencies):
  - Python parsing with structured syntax errors.
  - 17 static rules (CS001–CS017), each with a rationale.
  - Metrics: lines of code, cyclomatic complexity, nesting, Halstead volume and maintainability index.
  - Conservative time and space complexity estimates, reported as `unknown` when the evidence is insufficient.
  - A transparent seven-dimension quality score in which every deduction is traced.
  - `compare()`: diff, score and finding changes, per-function complexity, and validation of syntax and the public interface.
- **CLI** (`codeslop`):
  - `analyze` for files, directories and stdin, with text or JSON output, `--explain`, and the `--fail-under` and `--fail-on` quality gates.
  - `rules`.
  - `bench`, for sandboxed benchmarks.
  - Documented exit codes 0–4.
- **API** (`codeslop-api`, FastAPI):
  - `/analyze`, `/compare`, `/methodology` and `/health`.
  - Optional `/explain` and `/optimize` (AI) and `/benchmark` (sandbox).
  - Rate limits, size limits, explicit third-party consent for AI, and an OpenAPI reference at `/api/docs`.
  - Can serve the built web app from the same origin (`CODESLOP_WEB_DIST`).
- **Web app** (React, TypeScript, Tailwind, Monaco):
  - Landing page with a live example.
  - Analyzer with editor, findings and metrics.
  - Report page with JSON export.
  - Optimization Lab: side-by-side comparison, accept, copy, reject, and a "Measure it" benchmark panel.
  - Optional AI explanation panel.
  - Documentation rendered from the engine.
- **AI** (`codeslop-ai`, optional):
  - Providers: Claude (Anthropic SDK, structured outputs, server-side refusal fallback) and any OpenAI-compatible API (OpenAI, Ollama, LM Studio).
  - Answers are grounded in the engine report, and complexity claims the engine did not make are flagged as unverified.
  - An AI-style pattern assessment with a fixed non-attribution disclaimer, kept separate from the score.
- **Benchmarks** (`codeslop-bench`):
  - Each benchmark runs in a separate process with memory, CPU, wall-clock and file limits, a network namespace where available, and an audit hook.
  - Reports median time, peak memory, output equality and observed growth.
  - Off by default in the API.
- **Docs**: architecture (ADR-1 to ADR-10), scoring, rules, AI, benchmarking and security.
- CI on Python 3.11–3.13 and Node 22, plus a tag-triggered release workflow that builds wheels, sdists and the web bundle.

### Fixed (found by running Code Slop on its own source before release)
- CS003 no longer reports an expression as duplicated when a name in it is changed in place between the two occurrences, for example by `hits.popleft()`.
- CS008 no longer flags membership tests on a list that is rebuilt on every loop iteration, since such a list does not grow with the loop.

[Unreleased]: https://github.com/Dominati0/code-slop/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/Dominati0/code-slop/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/Dominati0/code-slop/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/Dominati0/code-slop/releases/tag/v0.1.0
