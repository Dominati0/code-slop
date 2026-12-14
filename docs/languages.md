# Languages

Code Slop analyzes Python natively, and JavaScript, TypeScript, C, C++, Java and Go through Tree-sitter. Rule-by-rule coverage is in [rules.md](rules.md).

## Python


64 rules across seven quality dimensions (32 of them apply to Python), including
unused variables, unreachable code, duplicated expressions, excessive nesting,
high cyclomatic complexity, loop-invariant work, list membership tests and
`count` / `index` scans inside loops, lists used as queues, sorting to take a
minimum, single-method classes, trivial wrappers, bare `except:`, mutable default
arguments, loops that run once, values compared with themselves, nested `if`s
that are one condition, unused imports, redundant conversions, handlers that
only rethrow, HTTP calls without a timeout, placeholder code ("In a real application, you would…"),
elided code (`# ... existing code ...`), placeholder secrets (`"your_api_key_here"`) and length checks
around loops that already handle the empty case. See
[docs/rules.md](rules.md).

## JavaScript and TypeScript

`.js`, `.mjs`, `.cjs`, `.jsx`, `.ts`, `.tsx`, `.mts` and `.cts` files are parsed
with Tree-sitter. 24 of the 64 rules are implemented for them; the others rest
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
39 rules are implemented for C and 43 for C++ (see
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

## Java and Go

`.java` and `.go` files are parsed with Tree-sitter. 21 rules are implemented
for Java and 18 for Go (see [docs/rules.md](rules.md#java)), including
their own: comparing strings with `==` (CS060) and `catch` blocks that only
print the stack trace (CS061) in Java, `defer` inside a loop (CS062) and
`errors.New(fmt.Sprintf(…))` (CS063) in Go. Rules the compiler already enforces
are left out (unreachable code in Java, unused variables and imports in Go).
Big-O estimates use the documented costs of the JDK collections
(`ArrayList.contains` O(n), `HashMap.get` O(1), `TreeMap` O(log n)) and of Go's
built-ins and standard library (`append` amortised O(1), `sort.Ints`
O(n log n)), and say `unknown` for calls into other files, `while` loops,
`range` over a channel and recursion.

```bash
uv run codeslop analyze examples/Sloppy.java examples/sloppy.go
```

The engine's core stays dependency-free: Tree-sitter parsing comes from the
optional extras `codeslop-engine[javascript]`, `[cpp]`, `[java]` and `[go]`,
which the CLI and API install.

