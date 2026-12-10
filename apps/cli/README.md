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
codeslop analyze main.py --explain       # + evidence, rationale, fixes, complexity reasoning
codeslop analyze main.py --format json   # JSON report on stdout
codeslop analyze src/ -o report.json     # analyse a directory, also write JSON to a file
cat main.py | codeslop analyze -         # read from stdin
codeslop rules                           # list every rule
codeslop --version
```

`--explain` explains each finding from static evidence: the code involved, why
the rule matters, the suggested fix, the confidence, and exactly how many points
it cost. AI-generated explanations are a separate, later feature.

Directories are searched recursively for Python files. `.venv`, `node_modules`,
`__pycache__`, `build`, `dist` and hidden directories are skipped.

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
