# Scoring methodology

The quality score is deterministic. It is computed only from static findings
and measured metrics, and every point deducted is recorded with the finding or
metric that caused it (`score.dimensions[].deductions` in the JSON report).
No LLM is involved, and the AI-style pattern assessment (a later phase) is
never part of this score.

## Formula

```
overall            = min(dimension_average, issue_bound)
dimension_average  = Σ weight[d] × score[d]
score[d]           = max(0, 100 − Σ deductions[d])
finding            = severity_points × confidence ÷ size_factor
size_factor        = max(1, √(code_lines ÷ 100))
issue_bound        = max(0, 100 − issue_density)
issue_density      = Σ (severity_points × confidence) over all findings × 100 ÷ max(100, code_lines)
```

`size_factor` dampens each dimension's deductions in larger files: a file with
400 lines of code needs about twice as many findings as a 100-line file to lose
the same dimension points. Files under 100 lines are not dampened.

The JSON report carries both halves (`score.dimension_average` and
`score.issue_density`), and the CLI and web report show which one set the
score.

### Why the overall score has an issue bound

Up to v0.2.0 the overall score was the weighted average alone. A weight caps
what one dimension can cost (a dimension with weight 0.15 can take at most 15
points off the total, and a medium finding costs it 12 × 0.15 = 1.8), and
findings tend to pile up in two or three dimensions while the others stay at
100. A file could therefore be full of findings and still look good: an AI's
answer to "write the most slop code you can" (now
`tests/fixtures/c/enterprise.c`) averages 86.8 across the dimensions with 26
findings in 269 lines, and the Python sloppy fixture averages 82.5 with
17 findings in 43 lines.

The issue bound counts every finding in full, whatever its dimension, as a rate
per 100 lines of code, so a long file is judged by the same rate as a short
one: one low finding (6 points × confidence) per 50 lines costs about 10 points,
a finding every ten lines costs about 55. It uses the same severity points and
confidences as the dimensions, so it adds no new constants. Metric deductions
(complexity, maintainability index, long lines, Big-O) stay in their dimensions
only: they measure the whole file rather than counting problems.

The bound was checked on code it was not tuned on. On the 157 C and C++ files
of this machine's toolchains and Python packages (CPython extension modules,
mypyc's runtime, Ruby gems, X11 transport code), the median score is 93.9 and
the lowest 68.2; on 360 Python files (this repository and the standard library)
the median is 91.1; on 339 JavaScript and TypeScript files the median is 92.0,
with minified bundles (one 6,000-character line) at the bottom. The enterprise
fixture scores 42.1, below every one of those C files.

## Weights

| Dimension | Weight | Fed by |
|-----------|-------:|--------|
| Efficiency | 0.20 | CS006, CS008, CS010; estimated time complexity ≥ O(n²) |
| Complexity | 0.15 | CS005; average cyclomatic complexity |
| Redundancy | 0.15 | CS001, CS002, CS003, CS022, CS023, CS024, CS025, CS026 |
| Readability | 0.15 | CS004, CS009, CS015, CS019, CS021; lines over 100 characters |
| Maintainability | 0.15 | average function maintainability index |
| Simplicity | 0.10 | CS007, CS011, CS012, CS016, CS018, CS020, CS027 |
| Reliability | 0.10 | CS013, CS014, CS017, CS028 |

## Severity points

| Severity | Points |
|----------|-------:|
| info | 2 |
| low | 6 |
| medium | 12 |
| high | 20 |

## Metric deductions

| Metric | Deduction |
|--------|-----------|
| Average cyclomatic complexity above 5 | `(avg − 5) × 4`, at most 40, on complexity |
| Average function maintainability index below 65 | `(65 − MI) × 1.5`, at most 60, on maintainability (file-level MI is used when there are no functions) |
| Lines longer than 100 characters | `count ÷ size_factor`, at most 15, on readability |
| Function estimated at O(n^k), k ≥ 2 | `4 × (k − 1) ÷ size_factor` per function, on efficiency |

## Metrics: measured, estimated, unknown

| Metric | Kind | How |
|--------|------|-----|
| Lines (total, code, comment, blank) | measured | Python tokenizer |
| Function and class counts | measured | AST |
| Cyclomatic complexity | measured | McCabe: 1 + `if`/`elif`, loops, `except`, boolean operators, comprehension clauses, ternaries, `match` cases |
| Nesting depth | measured | Block statements; `elif` is a sibling, not a level |
| Halstead volume | measured | AST operators and operands |
| Maintainability index | estimated | `max(0, (171 − 5.2·ln V − 0.23·CC − 16.2·ln SLOC) × 100 ÷ 171)`, the Visual Studio / Radon variant without the comment term |
| Time and space complexity | estimated **or** unknown | See below |

### Complexity estimates

The estimator returns `unknown` rather than guess. It gives up on:

* `while` loops (no static bound on iterations);
* recursion, including mutual recursion;
* calls to functions it cannot see (imports, methods on unknown objects);
* membership tests on values whose type (set/dict vs. list) is unknown;
* loops over data derived from an outer loop variable (`for cell in row`),
  where total work depends on the shape of the nested data.

When it does estimate, it states its assumptions, always including:
*n is the size of the largest input; every input collection is assumed to have
size n*. Calls to functions in the same file are resolved. Space estimates
count auxiliary allocations only, not the inputs.

**JavaScript and TypeScript** use the same contract (`js/complexity.py`), with
JavaScript's built-in costs: `push`/`pop`/`has`/`get`/`set` are O(1);
`map`/`filter`/`forEach`/`reduce`/… multiply the callback's cost by the
receiver's size; `sort` is O(n log n); spreads, `join`, `Object.keys` and
`Array.from` are O(n); `shift`/`unshift`/`splice` move the remaining elements
(O(n)). Counted loops are estimated only when the index has a constant step
(or constant scaling, giving O(log n)), the condition bounds it by a literal or
a size such as `xs.length` or `n`, and the body does not change it. Methods
that strings and arrays share (`includes`, `indexOf`, `slice`, `concat`) need
the receiver's type, from a literal or a TypeScript annotation; otherwise the
result is `unknown`. Values declared inside a loop body count as derived from
the loop, and so do callback parameters.

In both JavaScript and C/C++, an inner counted loop whose start or bound
follows an outer loop's index (`for (j = i + 1; j < n; j++)`) is estimated as
O(n) per outer iteration: the index stays within O(n), so this is an upper
bound, and the reasons say so.

**C and C++** use the same contract (`cfamily/complexity.py`) with the
specified costs of the C library and the C++ standard library. C string and
memory functions (`strlen`, `strcmp`, `memcpy`, `memset`, …) walk their buffer
(O(n)), so `strlen` in a loop condition makes the loop O(n²): the condition and
the update are costed on every iteration. Container kinds come from declared
types (parameters, locals and class fields): `std::vector` / `std::deque` /
`std::string` append and index in O(1) but `insert` / `erase` / `find` are O(n);
`std::unordered_*` operations are O(1) on average (noted, since the worst case
is O(n)); `std::set` / `std::map` operations are O(log n); `std::priority_queue`
push and pop are O(log n). Algorithms take their range as n: `std::find`,
`std::count`, `std::accumulate`, … are O(n), `std::sort` and `qsort` O(n log n),
`std::lower_bound`, `std::binary_search` and `bsearch` O(log n), and a lambda or
same-file function passed to them multiplies in. Range-`for` loops are O(n)
over a container and O(1) over a literal list or a fixed-size array. Names
defined as numbers in the file (`#define N 64`, enumerators, `const` /
`constexpr` numbers) bound loops in O(1). Space counts containers built with a
size or by copying (`std::vector<int> v(n)`), elements added inside loops,
`new T[n]`, `malloc` / `calloc` / `realloc` with a size related to n, `strdup`
and variable-length arrays; memory allocated inside a loop is assumed to be
kept. `while` / `do` loops, `goto`, calls to macros, functions in other files
and function pointers, methods on values of unknown type, recursion, and
functions containing an unreadable spot are `unknown` with the reason.

**Java and Go** share one estimator (`treesitter/estimate.py`) with the
documented costs of their libraries. In Java, collection kinds come from
declared types (fields, parameters, locals; `var` takes the constructor's
type): `ArrayList` get / set / add are O(1) and contains / indexOf / remove
O(n), `LinkedList.get` is O(n), `HashMap` / `HashSet` operations O(1),
`TreeMap` / `TreeSet` / `PriorityQueue` insertions and removals O(log n), and
`Arrays.sort` / `Collections.sort` / `List.sort` O(n log n). In Go, `append`
is amortised O(1), `copy` and `make([]T, n)` O(n), map operations O(1),
`sort.*` / `slices.Sort*` O(n log n), `slices.Contains` / `slices.Index` O(n)
and `sort.Search` / `slices.BinarySearch` O(log n). For-each and `range` loops
are O(n) over a collection and O(1) over a literal; `static final` numbers and
Go `const` names bound counted loops in O(1). Space counts arrays and slices
allocated with a size related to n, collection copies, and elements added
inside loops (`add`, `put`, `append`, `StringBuilder.append`,
`strings.Builder.WriteString`). `while` / `do` loops, Go's condition-only `for`,
`range` over a channel or an iterator, recursion, calls to methods or packages
outside the file, and methods on values whose type is not declared are
`unknown` with the reason. String length is not modelled, as for Python.

## Strengths are not scored

Reports also list strengths, good practices verified from the file (see
[strengths.md](strengths.md)). They are informational only: no strength adds
points or cancels a deduction.

## Limitations

* A high score means the rules found little to object to, not that the design is good.
* Rules are heuristics; some findings are intentional in context.
* Complexity deductions use estimates, and some quadratic algorithms are unavoidable.
* The maintainability index is an empirical formula calibrated on other codebases.
* Weights and severity points are a starting calibration and will be revised
  against real-world code. Changes will be recorded in the changelog.
* The issue bound counts findings, so a rule that fires wrongly costs more than
  it did under the weighted average alone. Rules stay conservative for that
  reason (see "Design principles for rules" in docs/rules.md).
