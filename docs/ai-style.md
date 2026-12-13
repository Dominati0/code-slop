# AI-style signals

Every report carries an `ai_style` assessment: stylistic patterns often found in
generated code, read from the file without any AI. It is a **heuristic**. It is
never a claim about who or what wrote the code (people write all of these
patterns too), and it is **never part of the quality score**. Each signal lists
the lines it was read from, so a reader can judge it.

The patterns come from the [slop corpus](../tests/fixtures/slop-corpus/README.md).
Patterns that can be told apart from legitimate code by reading one file became
rules and are scored (see [rules.md](rules.md#rules-taught-by-the-slop-corpus));
the ones below cannot, so they stay signals.

| ID | Name | What is seen |
|----|------|--------------|
| AIS001 | `restating-comments` | At least 3 full-line comments, and at least 40% of them, that only say what the line right below says ("# Increment the count" over `count += 1`). Comments that explain (*because*, *avoid*, *note*, *TODO*, …), headings followed by a blank line and `##` comments are not counted. |
| AIS002 | `boilerplate-docstrings` | Python `Args:` sections and JSDoc blocks (with `@returns`) whose every parameter description only repeats the parameter's name and type ("numbers (list): A list of numbers."). |
| AIS003 | `generic-class-names` | `…Manager`, `…Service`, `…Handler`, `…Processor`, `…Helper`, `…Utils`, `…Engine`, `…Wrapper` classes (C structs included) with one or two methods. |
| AIS004 | `emoji-in-output` | String literals containing emoji (✅, ❌, 🚀, …). |
| AIS005 | `step-comments` | Two or more "Step 1:" style comments narrating the code. |
| AIS006 | `mock-data` | Sample data such as "John Doe", "example.com", "123 Main St", "txn_123456". |
| AIS007 | `await-in-loop` | (JS/TS) `await` inside a `for` / `for…of` loop on an expression that uses the loop's own item or index (`await api.get("/w/" + id)`): one independent request per element, run one after another. `while` / `do` loops (polling, pagination, retries), `for await` (a stream), pauses and locks (`sleep`, `delay`, `retry`, `acquire`, …) and awaits that do not depend on the item are not counted. Often still correct (rate limits, ordering), hence a signal and not a rule. |
| AIS008 | `any-types` | (TS) three or more `any` annotations together with `as any` casts. |
| AIS009 | `realloc-by-one` | (C) `realloc(p, (n + 1) * …)` inside a loop: growing a buffer one element at a time. |
| AIS010 | `success-flag-struct` | (C/C++) result structs with both a success flag and an error code / status field. |
| AIS011 | `redundant-type-checks` | (Python) `if not isinstance(x, T): raise …` where `x` is already annotated `T`. |
| AIS012 | `grandiose-names` | Class or function names with "Enterprise", "Universal", "Ultimate", "Advanced", "Robust", … |
| AIS013 | `swallowed-exception` | (Python) `except Exception` (or bare `except`) handlers that only print or log the error and then return `None` / `False`, `pass` or `continue`. (JS/TS) `catch` blocks that only `console.*` / `logger.*` the error and then return `null`, `undefined`, `false`, `[]`, `{}`, `""`, `0` or `-1`: a stand-in the caller cannot tell from a real result. A `catch` that logs and carries on without returning is common in scripts and is not counted. Sometimes right at a program's top level, hence a signal. |
| AIS014 | `chatty-comments` | Two or more comments written to the reader of a tutorial rather than to a maintainer: "feel free to", "adjust as needed", "customize this to fit your needs", "replace this with your own", "make sure to install", "this is a simple implementation". Phrases common in libraries' documentation for their users ("you can use", "if you want", "you may wish to adjust") are deliberately absent. |
| AIS015 | `example-usage` | An "Example usage" / "Usage example" comment at module level, in `if __name__ == "__main__":` or in `main()`, in a file that is not a test, an example or documentation: a demonstration left in the module. |

Findings of CS021 (banner comments), CS023 (store-then-return), CS031
(placeholder comments), CS032 (handlers that only rethrow), CS064 (elided code) and
CS065 (placeholder secrets) are also listed as signals, under their rule ID. They are scored once, as findings; listing them
here does not count them again.

## Assessment

The number of distinct signals sets the level: none, or a file under 8 code
lines, is `insufficient_evidence`; one is `few_signals`; two or three are
`some_signals`; four or more are `many_signals`. Every assessment carries a
fixed disclaimer.

Measured on 2,927 real-world files (CPython, Django, Flask, requests, Express,
axios, Lua, Redis, LevelDB, Dear ImGui, TheAlgorithms/C-Plus-Plus and VS Code's
`base`, tests excluded): 92.9% `insufficient_evidence`, 6.6% `few_signals`,
0.5% `some_signals`, none `many_signals`. On the slop corpus every entry marked
`heuristic` raises at least one signal, and no clean rewrite raises any.

Second calibration (December 2026), 19,214 files of Django, Flask, requests, httpx,
Rich, FastAPI, scikit-learn, TheAlgorithms (Python and C++), Express, axios, lodash,
Next.js, VS Code, Redis, curl, Dear ImGui and LevelDB, tests and vendored code
excluded, measured with `benchmarks/real_world.py`. Narrowing AIS007 to per-item
requests took it from 1,135 files to 643, so although AIS013 now reads JavaScript
and AIS014 / AIS015 are new, fewer files raise any signal than before:

| | before | after |
|---|---|---|
| `insufficient_evidence` | 87.5% | 89.5% |
| `few_signals` | 11.5% | 9.6% |
| `some_signals` | 1.0% | 0.8% |
| `many_signals` | 1 file | 1 file |

Of the new signals, AIS014 raised in no file, AIS015 in 20 (17 of them in
TheAlgorithms/Python) and AIS013 in 39.

## Where it shows

* JSON reports and the API: `ai_style` (`assessment`, `signals`, `disclaimer`).
* CLI: an "AI-style signals" table after the findings, when there is at least
  one signal.
* AI Explain (optional, see [ai.md](ai.md)): the signals are passed to the
  model as evidence; it confirms the ones the code supports, may add others it
  can point to, and is told it must not claim authorship.
