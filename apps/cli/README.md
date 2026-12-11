# codeslop CLI

The Code Slop command-line interface. It imports `codeslop_engine` directly, so
its results are identical to the API's, and it needs no AI key or network access.

## Install (from the repository)

```bash
uv sync
uv run codeslop --version
```

## Usage

```bash
codeslop analyze main.py                 # terminal report
codeslop analyze main.py --explain       # annotated code + evidence, rationale, fixes, complexity reasoning
codeslop analyze main.py --show-code     # your code, with the lines to fix marked and the fix under each
codeslop analyze big.py --full-code      # the same, without hiding clean stretches of long files
codeslop analyze lab.c --fix             # repair what is safe to repair: shows a diff, asks before writing
codeslop analyze lab.c --fix --yes       # ...and writes without asking
codeslop analyze lab.c --learn           # learning mode: the idea and an exercise per kind of finding
codeslop analyze lab.c --learn --lang id # ...in Bahasa Indonesia
codeslop analyze main.py --format json   # JSON report on stdout
codeslop analyze src/ -o report.json     # analyse a directory, also write JSON to a file
cat main.py | codeslop analyze -         # read from stdin (Python by default)
cat app.ts | codeslop analyze - -l typescript   # stdin in another language
codeslop analyze web/src/                # JavaScript and TypeScript files too
codeslop analyze native/                 # C and C++ files too
codeslop rules                           # list every rule and the languages it covers
codeslop --version
```

`--explain` explains each finding from static evidence: the code involved, why
the rule matters, the suggested fix, the confidence, and exactly how many points
it cost. AI-generated explanations are a separate, later feature.

`--show-code` (`-c`) prints the file itself (`--explain` includes this listing too) with line numbers and syntax
highlighting. Each line where a finding starts is marked `▶` in its severity
colour, with the rule ID, the message and a `fix:` line underneath; a one-line
finding also gets `^^^` under the exact columns, and the rest of a multi-line
finding carries a `│` bar. Functions with no finding inside them get a green
`✓ … no findings`. Files longer than 60 lines hide clean stretches (keeping two
lines of context and every function header); `--full-code` shows every line.
In C and C++ files, lines that follow a verified good practice (a `scanf`
width that fits the buffer, `fgets(buf, sizeof buf, …)`, a checked `malloc` or
`fopen`, const pointer parameters, a loop bounded by the array size) get a green
`✓ GOOD GPxxx` note; the plain report lists them under "Done right" and
`codeslop rules` lists the checks. They never change the score
([docs/strengths.md](../../docs/strengths.md)).
Everything comes from the engine's report, so the listing always agrees with
`--format json`. A file with a syntax error shows the failing line instead.

`--fix` repairs only the findings whose fix is mechanical and fully visible in the file (an unbounded
`scanf("%s", buf)` into a declared `char buf[50]` becomes `%49s`, `if (p) free(p);` becomes `free(p);`,
an unused import goes). It prints each fix and a diff, re-analyses the result (and, for C/C++, runs the
installed compiler with `-fsyntax-only`), and writes the file only after a `y` at the prompt or with `--yes`.
Without a terminal and without `--yes`, nothing is written. The list of fixes and their conditions:
[docs/fixes.md](../../docs/fixes.md).

`--learn` adds, for each kind of finding in the file, the idea behind the rule in two or three sentences and a
small exercise to rewrite, with the answers collected at the end so they can be tried first. Every rule has a
lesson in English and Bahasa Indonesia (`--lang en|id`; by default `$CODESLOP_LANG`, else Indonesian when the
system locale is, else English). With `--format json`, each report gets a `lessons` list.

Directories are searched recursively for Python, JavaScript, TypeScript, C,
C++, Java and Go files (`.py`, `.pyi`, `.js`, `.mjs`, `.cjs`, `.jsx`, `.ts`, `.tsx`, `.mts`,
`.cts`, `.c`, `.h`, `.cpp`, `.cc`, `.cxx`, `.c++`, `.hpp`, `.hh`, `.hxx`, `.h++`,
`.ipp`, `.java`, `.go`). `.venv`, `node_modules`, `__pycache__`, `build`, `dist`, `coverage`,
`out`, `.next`, `.nuxt` and hidden directories are skipped, as are generated
`*.min.js`, `*.bundle.js` and `*.d.ts` files (name a file explicitly to analyse
it anyway). Files are detected by extension; `--language` applies to stdin only.

## Quality gates for CI

```bash
codeslop analyze src/ --fail-under 80      # fail if any file scores below 80
codeslop analyze src/ --fail-on high       # fail on any high-severity finding
```

## Benchmarks

```bash
codeslop bench slow.py -F dedupe --sizes 100,1000,10000 --against fast.py
codeslop bench slow.py -F dedupe --input "list[str]" --format json
```

Runs the function on generated inputs in a sandboxed process (memory, CPU and
time limits, no file writes, no network where Linux allows it) and reports the
median time, peak memory, output equality and observed growth. Input kinds:
`list[int]`, `sorted list[int]`, `list[str]`, `str`, `int`. Details:
[docs/benchmarking.md](../../docs/benchmarking.md).

## Exit codes

| Code | Meaning |
|-----:|---------|
| 0 | Analysis completed and no quality gate failed |
| 1 | A quality gate failed (`--fail-under`, `--fail-on`) |
| 2 | Usage or input error: missing file, unsupported language, file too large, unreadable file |
| 3 | At least one file has a syntax error, so it could not be analysed |
| 4 | `bench`: the code failed or was stopped inside the sandbox, or the two versions returned different outputs |

## JSON output

For a single file or stdin, the output is exactly the engine's report
(`AnalysisReport.to_dict()`), which is the same shape the API returns. For
several files or a directory, reports are wrapped:

```json
{
  "schema_version": "1",
  "engine_version": "0.1.0.dev0",
  "summary": {"files": 2, "parsed": 2, "findings": 16, "mean_score": 91.5},
  "reports": [ { "...": "one engine report per file" } ]
}
```

Colour follows the terminal; set `NO_COLOR=1` to disable it.
