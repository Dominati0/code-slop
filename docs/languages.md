# Languages

Code Slop analyzes Python natively, and JavaScript, TypeScript, C and C++ through Tree-sitter. Rule-by-rule coverage is in [rules.md](rules.md).

## Python


43 rules across seven quality dimensions (29 of them apply to Python), including
unused variables, unreachable code, duplicated expressions, excessive nesting,
high cyclomatic complexity, loop-invariant work, list membership tests and
`count` / `index` scans inside loops, lists used as queues, sorting to take a
minimum, single-method classes, trivial wrappers, bare `except:`, mutable default
arguments, loops that run once, values compared with themselves, nested `if`s
that are one condition, unused imports, redundant conversions, handlers that
only rethrow, HTTP calls without a timeout and placeholder code ("In a real application, you would…"). See
[docs/rules.md](rules.md).

## JavaScript and TypeScript

`.js`, `.mjs`, `.cjs`, `.jsx`, `.ts`, `.tsx`, `.mts` and `.cts` files are parsed
with Tree-sitter. 21 of the 43 rules are implemented for them; the others rest
on Python or C semantics that JavaScript does not share and are skipped (see
[docs/rules.md](rules.md#javascript-and-typescript)). Metrics and scoring
use the same definitions as for Python, and so do the conservative Big-O
estimates: they model the usual costs of arrays, strings, `Set` and `Map`, and
report `unknown` when a loop bound, a call or a value's type cannot be read
from the code (TypeScript annotations help). The Optimization Lab, AI features
and benchmarks remain Python only.

```bash
uv run codeslop analyze examples/sloppy.js
cat snippet.ts | uv run codeslop analyze - --language typescript
```

## C and C++

`.c`, `.h`, `.cpp`, `.cc`, `.cxx`, `.hpp` and the other usual C++ extensions
are parsed with Tree-sitter, one file at a time and without the preprocessor.
23 rules are implemented for C and 28 for C++ (see
[docs/rules.md](rules.md#c-and-c)), including C-specific ones for
assignments that change nothing, temporaries that only relay a value, loops
without an effect, unused includes and definitions, and unbounded string
writes (`gets`, `sprintf`, `strcpy`, `scanf("%s")`), sizes larger than their buffer
and allocations used before a NULL check. Big-O estimates use the specified
costs of the C library and the C++ standard library (`strlen` is O(n),
`push_back` O(1), `std::set` lookups O(log n), `std::sort` O(n log n)), and say
`unknown` for macros, calls into other files, `while` loops and recursion.
Macros the grammar cannot read are listed in the report and skipped rather
than guessed at.

```bash
uv run codeslop analyze examples/sloppy.c examples/sloppy.cpp
```

The engine's core stays dependency-free: Tree-sitter parsing comes from the
optional extras `codeslop-engine[javascript]` and `codeslop-engine[cpp]`, which
the CLI and API install.

