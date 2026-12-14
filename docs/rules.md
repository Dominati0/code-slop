# Rule catalogue

Every finding carries a rule ID, severity, dimension, message, source location,
evidence, a confidence between 0 and 1, and a suggested improvement.

| ID | Name | Dimension | What it detects |
|----|------|-----------|-----------------|
| CS001 | `unused-variable` | redundancy | A local variable is assigned but its value is never read. |
| CS002 | `unreachable-code` | redundancy | Statements after `return`, `raise`, `break` or `continue` in the same block. |
| CS003 | `duplicate-expression` | redundancy | The same non-trivial expression computed more than once on values that do not change in between. |
| CS004 | `excessive-nesting` | readability | Blocks nested deeper than the limit (`elif` does not count as nesting). |
| CS005 | `high-cyclomatic-complexity` | complexity | A function with more independent paths than the limit. |
| CS006 | `loop-invariant-computation` | efficiency | A linear-time call (`sorted`, `sum`, `max`, …) whose inputs do not change inside the loop. |
| CS007 | `single-method-class` | simplicity | A class with only `__init__` and one public method. |
| CS008 | `list-membership-in-loop` | efficiency | `x in some_list`, `some_list.count(x)` or `some_list.index(x)` inside a loop, when `some_list` is provably a list (and, for `count` / `index`, not changed in the loop). Suggests a set, `collections.Counter` or a position map built once. |
| CS009 | `range-len-indexing` | readability | `for i in range(len(xs))` with `xs[i]` in the body. |
| CS010 | `string-concatenation-in-loop` | efficiency | A string built with `+=` inside a loop. |
| CS011 | `trivial-wrapper` | simplicity | A function that only forwards its parameters, unchanged, to another call. |
| CS012 | `redundant-boolean` | simplicity | `if c: return True else: return False`, or `x == True`. |
| CS013 | `bare-except` | reliability | `except:` with no exception type. |
| CS014 | `mutable-default-argument` | reliability | `def f(x=[])` and similar shared mutable defaults. |
| CS015 | `long-function` | readability | A function longer than the line limit. |
| CS016 | `too-many-parameters` | simplicity | More parameters than the limit (`self`/`cls` excluded). |
| CS017 | `silenced-exception` | reliability | An exception handler whose body is only `pass` or `...`. |
| CS018 | `single-iteration-loop` | simplicity | A loop whose constant bounds make it run exactly once (or never): `for _ in range(1)`, `for v in [x]`, or `i = 0` … `while i < 1: …; i += 1`. |
| CS019 | `self-comparison` | readability | A value compared with itself (`x != x`, `x < x`): always true or false, or an obscure NaN test. Operands with calls are skipped. |
| CS020 | `collapsible-if` | simplicity | An `if` without `else` whose only statement is another `if` without `else` (as ruff's SIM102 and Sonar's S1066). A chain is reported once. |
| CS021 | `banner-comments` | readability | Decorative banners (a run of 8 or more `=`, `-`, `*`, `#`, …) above nearly every definition: at least three banners, at least half of them heading a single definition, and at least one banner for every two definitions. Reported once per file. |
| CS022–CS030 | | | C and C++ (CS023 also Python and JavaScript); see below. |
| CS031–CS043 | | | Taught by the slop corpus; see [below](#rules-taught-by-the-slop-corpus). |
| CS060–CS063 | | | Java and Go; see [Java](#java) and [Go](#go). |
| CS044–CS057 | | | C lab mistakes (C, most also C++); see [below](#c-lab-rules). |
| CS064–CS066 | | | Taught by the slop corpus (second round); see [below](#rules-taught-by-the-slop-corpus). |

## JavaScript and TypeScript

The same rule IDs apply to JavaScript and TypeScript (parsed with Tree-sitter,
JSX and TSX included). Each implementation reports only what JavaScript
semantics support, so some are adapted and five are not ported.

| ID | In JavaScript / TypeScript |
|----|----------------------------|
| CS001 | `const`/`let`/`var` declared in a function and never read (closures, shorthand properties and JSX count as reads). Skipped in functions using `eval` or `with`, and for names left out of an object rest pattern (`const {a, ...rest} = o`). |
| CS002 | Statements after `return`, `throw`, `break` or `continue`. Hoisted function declarations, `var x;` without an initialiser and type-only declarations are not dead code. |
| CS004, CS005, CS015, CS016 | As for Python. Cyclomatic complexity counts the decision points ESLint's `complexity` rule counts: `if`, `?:`, loops, `catch`, `case`, `&&`, `\|\|`, `??` and their assignment forms. A TypeScript `this` parameter is not counted. |
| CS007 | A class with only a `constructor` and one public method, no `extends`/`implements`, fields, static members, accessors or decorators. |
| CS008 | `arr.includes(x)` / `indexOf` / `lastIndexOf` inside a loop or an iterating array callback (`map`, `filter`, `some`, …) when `arr` is provably assigned an array literal and is not rebuilt inside the loop. |
| CS009 | `for (let i = 0; i < xs.length; i++)` whose body uses `i` only to read `xs[i]`; suggests `for...of`. |
| CS011 | A function declaration or `const f = (…) => g(…)` that only forwards its parameters. Methods, object properties, class fields, `async` and generator functions are skipped; forwarding to a method (`this`-binding) or with typed parameters gets lower confidence. |
| CS012 | `if (c) return true; else return false;` and `c ? true : false`. `x === true` is not reported: strict equality is also a type check in JavaScript. |
| CS017 | An empty `catch` block or an empty `.catch(() => {})` callback. Lower confidence when the block contains a comment. |
| CS018 | `for (let i = 0; i < 1; i++)` and `let c = 0;` … `while (c < 1) { …; c++; }`, as in C (closures that write `c` keep the loop). |
| CS019 | `x !== x` and friends; suggests `Number.isNaN(x)`. |
| CS020, CS021 | As for C. |

CS022 and CS024–CS030 are not ported: they rest on C's value semantics, headers and
fixed-size buffers. CS023 is, in its "assigned, then returned" form (see
[below](#rules-taught-by-the-slop-corpus)), and so are CS031, CS032, CS036, CS042, CS064, CS065 and CS066.

Not ported, because their premise does not hold in JavaScript:

* **CS003 duplicate-expression** and **CS006 loop-invariant-computation** need to
  know which calls are pure; a single-file view of JavaScript cannot prove that.
* **CS010 string-concatenation-in-loop**: JavaScript engines build strings with
  ropes, so `+=` in a loop is not the quadratic trap it can be in Python.
* **CS013 bare-except**: JavaScript has no typed `catch`, so catching
  everything is not a choice the code makes.
* **CS014 mutable-default-argument**: JavaScript evaluates default parameters
  on every call.

Functions are the named functions, methods, functions assigned to a name, and
anonymous functions with a block body (callbacks, shown as `<anonymous@LINE>`).
Expression-bodied anonymous arrows such as `x => x + 1` are treated like Python
lambdas: part of the enclosing function.

Tree-sitter's grammars occasionally reject valid code in rare automatic
semicolon insertion and regex-versus-division edge cases. Such files are
reported as syntax errors rather than analysed from a partial tree.

## C and C++

The same rule IDs apply to C (`.c`, `.h`) and C++ (`.cpp`, `.cc`, `.cxx`,
`.c++`, `.hpp`, `.hh`, `.hxx`, `.h++`, `.ipp`), parsed with Tree-sitter. A
`.h` header is read with the C grammar, or the C++ one when that reads it
better. 39 rules are implemented for C and 43 for C++ (including CS031–CS033,
CS037–CS039, CS064 and CS065 [below](#rules-taught-by-the-slop-corpus)).

| ID | In C / C++ |
|----|------------|
| CS001 | A local of a primitive type (`int`, `size_t`, `char *`, arrays of them) declared in a function and never read. Objects of class type are skipped (their constructor or destructor may be the point, as with `std::lock_guard`), and so are references, `extern`, `[[maybe_unused]]` / `__attribute__((unused))`, names starting with `_`, and functions with inline assembly. `(void)x;` counts as a read. |
| CS002 | Statements after `return`, `break`, `continue`, `goto` or `throw` in the same block or `case`. Scanning stops at a label or `case` (a jump target) and at a preprocessor directive; declarations without an initialiser and type definitions are not dead code. |
| CS004, CS005, CS015, CS016 | As for Python. Cyclomatic complexity counts `if`, loops, `case` with a value (not `default`), `catch`, `?:`, `&&` and `\|\|` (and `and` / `or`). `(void)` is an empty parameter list. Methods, out-of-line `Class::method` definitions and lambdas are functions. |
| CS008 (C++) | `std::find` / `std::count` over `v.begin(), v.end()` inside a loop, when `v` is a local or parameter declared as `std::vector`, `std::deque` or `std::list` and is not rebuilt inside the loop. Suggests a `std::unordered_set`. |
| CS009 (C++) | `for (size_t i = 0; i < v.size(); ++i)` whose body uses `i` only to read `v[i]`; suggests a range-for. Writes, `&v[i]` and other uses of `i` keep the loop. |
| CS012 | `if (c) return true; else return false;` and `c ? true : false`. The suggestion keeps the condition when it is already a comparison, and otherwise converts it explicitly (`static_cast<bool>(c)` in C++, `(c) != 0` in C). `x == true` is not reported: for an integer it is not the same as `x`. `if constexpr` is skipped. |
| CS017 (C++) | An empty `catch` block, including `catch (...) {}`. Lower confidence when the block contains a comment. |
| CS001 (C) | In C (not C++, and not in `.h` files, which may be C++), locals of struct, union, enum and typedef'd types count too: C types have no constructor or destructor. |
| CS012 | Also `return 1;` / `return 0;`, C's spelling of a boolean result. |
| CS018 | `for (i = 0; i < 1; i++)` with integer literal bounds and a step of ±1 that the body does not change (nor take the address of), and `int n = 0;` … `while (n < 1) { …; n++; }` where that increment is the only write to `n` in the function. `do { … } while (0)` is not reported: it is the standard macro idiom. |
| CS019 | Suggests `isnan(x)` (`std::isnan` in C++). Operands may be names, fields and subscripts, not calls or increments. |
| CS020 | `if constexpr` and C++17 `if (init; cond)` are not merged. |
| CS021 | Definitions are functions, methods, lambdas, types and classes. |

Rules specific to C and C++ (their premise rests on C's value semantics, headers, the
preprocessor or fixed-size buffers):

| ID | Name | Dimension | What it detects |
|----|------|-----------|-----------------|
| CS022 | `redundant-assignment` | redundancy | `x = K;` where the local scalar `x` already holds the literal `K` on every path, found by constant propagation over the function's structured statements (branches joined by intersection; a loop or `switch` forgets what it writes). Functions with `goto`, inline assembly or (C++) lambdas are skipped, as are variables whose address is taken and, in C++, variables passed by name to a call (it may take a reference). Reported once per variable. |
| CS023 | `redundant-temporary` | redundancy | `T y = x;` where `x` is a scalar local or parameter of the same type and neither changes afterwards; or `y = expr;` / `T y = expr;` immediately followed by `return y;` when `y` has the function's return type. Different types are skipped: the conversion may be the point. |
| CS024 | `loop-without-effect` | redundancy | A counted `for` loop directly in a function body whose writes all go to scalar locals that are never read afterwards (the next statement that mentions them overwrites them, or none does), and whose calls are all to pure functions: the C library's (`strlen`, `sqrt`, `isdigit`, …) or the file's own functions that only read their arguments and write their own locals (C only; C++ overloads are not resolved). Returns, `while` loops, `switch` and writes through pointers, fields or arrays keep the loop. |
| CS025 (C) | `unused-include` | redundancy | `#include <h>` for a standard header (assert, ctype, errno, float, limits, math, stdbool, stddef, stdint, stdio, stdlib, string, time) none of whose names appears in the file (comments and strings excluded, macro bodies included); or one whose only names used are shared with another included header that is needed anyway (`<stdlib.h>` included for `NULL` next to `<stdio.h>`), unless the header is where those names belong (`<stddef.h>` for `NULL`). Headers are listed with common POSIX additions. Not reported in headers, in C++, or before a local `#include "…"` that may rely on it. |
| CS026 | `unused-definition` | redundancy | In a source file (not a header): a `#define` never used (except `_`-prefixed feature macros and macros defined before an `#include`, which may configure it); a file-level type whose names (typedef name, tag, enumerators) never appear again; a `static` function never referenced; and, at confidence 0.6, a non-static function never referenced in a file that defines `main`. Functions with an attribute on their definition or prototype (`__attribute__((constructor))`) are skipped. |
| CS027 | `intermediate-buffer` | simplicity | A local `char` array used exactly twice: written by `sprintf` / `snprintf` / `strcpy` / `memcpy` / …, then read once as the source of `strcpy` / `strncpy` / `memcpy` / `strcat`. Suggests writing to the destination directly. |
| CS028 | `unbounded-string-write` | reliability | `gets` (high); `sprintf` / `vsprintf`; `strcpy` / `strcat` whose source is not a string literal; and `scanf` / `fscanf` / `sscanf` with a literal format containing `%s` or `%[` without a width. Confidence is 0.6 for `sprintf` and `strcpy`, whose arguments may be known to fit. `strcpy(dst, src)` is not reported when `src` provably fits: both sizes are known (declared, or passed by every caller, see below) and `src`'s is no larger. |
| CS029 | `buffer-size-mismatch` | reliability | A size larger than the buffer it guards, when the buffer is an array declared in the file (one dimension, size a literal or a numeric `#define`): a `scanf` / `fscanf` / `sscanf` width `%Ns` or `%N[` with N ≥ the array size (no room for `\0`); an `fgets` / `snprintf` / `vsnprintf` size that is a larger constant or `sizeof` of a larger array (high, confidence 0.95); or `sizeof p` where `p` is a pointer parameter or local (medium, 0.85). Sizes are followed across functions: when the buffer is a pointer parameter and every call in the file passes a declared array (directly or through up to three levels of parameters), the smallest of those arrays is the limit (high, 0.9). No claim is made when the function's address is taken, it has several definitions, or the parameter is reassigned. The good side is strengths GP001 and GP002 ([strengths.md](strengths.md)). |
| CS030 | `unchecked-result` | reliability | The result of `malloc`, `calloc`, `realloc`, `aligned_alloc`, `strdup`, `strndup`, `fopen`, `fdopen` or `tmpfile`, stored in a variable whose first later use dereferences it (`p[i]`, `p->f`, `*p`, or passing it to a C library function that dereferences its arguments, such as `fclose` or `strcpy`) before any NULL test (medium, 0.75). Returning the pointer, storing it or passing it to the file's own functions is not reported: the check may happen there. Also `p = realloc(p, n)`, which loses the block when `realloc` fails (0.9). The good side is strength GP003. |

The pattern "verify the result by computing it again" (a `verify_calculation(a, b, r)`
that recomputes `a + b`) is not a rule: telling a deliberate cross-check from a
redundant one needs to know that two different-looking computations are the
same, which static analysis of one file cannot prove.

Not ported, because their premise does not hold in C or C++:

* **CS003 duplicate-expression** and **CS006 loop-invariant-computation** need to
  know which calls are pure, and any call may be a macro.
* **CS007 single-method-class**: function objects with one `operator()` or
  `run()` are idiomatic C++.
* **CS010 string-concatenation-in-loop**: `std::string::operator+=` appends in
  amortised O(1).
* **CS011 trivial-wrapper**: thin wrappers are how C keeps a stable ABI and how
  headers expose inline APIs.
* **CS025 unused-include** in C++: standard library headers include each other
  in implementation-defined ways, so "nothing from it is used" cannot be read
  from one file.
* **CS013 bare-except**: its premise (catching Ctrl+C and interpreter shutdown)
  is Python's; an empty `catch (...)` is still reported by CS017.
* **CS014 mutable-default-argument**: C++ evaluates default arguments on every
  call.

Files are read one at a time **without the preprocessor**: macros are not
expanded and every `#if` branch is parsed. Real C and C++ code uses macros the
grammar cannot read (`LUA_API int f(void)`, `class EXPORT Name`,
`GUARDED_BY(mu)`), so unlike JavaScript a file with a few unreadable spots is
still analysed. Tree-sitter isolates each spot in an ERROR node; the report's
limitations list them, rules skip the blocks and functions that contain one,
and those functions get an `unknown` complexity estimate. A file whose
unreadable spots cover more than a quarter of its text is reported as a syntax
error. A macro used like a statement (`FOR_EACH(x, list) { … }`) is an unknown
call.

## Java

The same rule IDs apply to Java (`.java`), parsed with Tree-sitter (tree-sitter-java 0.23, Java 21: records,
sealed types, pattern matching and switch expressions). As for JavaScript, a file the grammar cannot read is a
syntax error rather than a guess. 21 rules are implemented, two of them Java's own.

| ID | In Java |
|----|---------|
| CS001 | A local variable declared in a method, constructor or block lambda and never read (lambdas and anonymous classes that read it count). Locals with an annotation (`@SuppressWarnings("unused")`) and names that say the value is deliberately unused (`ignored`, `unused`, `expected`, `_`, …) are skipped. |
| CS004, CS005, CS015, CS016 | As for Python. Cyclomatic complexity counts `if`, loops, `case` labels with a value (not `default`), `catch`, `?:`, `&&` and `\|\|`, as PMD and Checkstyle do. Methods, constructors, compact record constructors and lambdas with a block body are functions. |
| CS008 | `xs.contains(x)` / `indexOf` / `lastIndexOf` inside a loop, when `xs` is a field, parameter or local declared `List`, `ArrayList`, `LinkedList` or `Vector` (not `Collection`, which may be a set) and the loop does not reassign it. Suggests a `HashSet`. |
| CS009 | `for (int i = 0; i < xs.length; i++)` / `i < xs.size()` whose body uses `i` only to read `xs[i]` / `xs.get(i)`; suggests an enhanced `for`. Writes (`xs[i] = …`, `xs[i]++`) keep the loop. |
| CS010 | A local or parameter declared `String`, grown with `+=` or `s = s + …` inside a loop and declared outside it. Medium, 0.85: every step copies the whole string. |
| CS012 | `if (c) return true; else return false;`, `c ? true : false`, and `b == true` / `b != false` (Java's `boolean` makes them redundant; the suggestion mentions `Boolean.TRUE.equals` for a nullable `Boolean`). |
| CS017 | An empty `catch` block. Lower confidence when it holds a comment; skipped when the variable's name says it is deliberate (`ignored`, `expected`, `tolerated`, `acceptable`, `success`, …), the convention IntelliJ and Guava use. |
| CS018–CS021, CS031 | As for C. CS019 suggests `Double.isNaN(x)`. |
| CS064, CS065 | As for every language: `// ... rest of the implementation` and `/* ... other methods ... */` comments, and placeholder secrets in string literals. Real-world check: 0 hits in the files below. |
| CS023 | `T x = expr; return x;` where `T` is `var` or the method's return type (a different declared type may be a deliberate conversion); declarations with an annotation are skipped. |
| CS032 | A `try` whose every `catch` only rethrows what it caught (`catch (IOException e) { throw e; }`). With `finally` or resources, the suggestion keeps the `try`. |

Rules specific to Java:

| ID | Name | Dimension | What it detects |
|----|------|-----------|-----------------|
| CS060 | `string-reference-comparison` | reliability | `s == "literal"` / `s != "literal"`: `==` compares references, which works for interned literals and fails for the same text read at run time. Comparisons with `null` and between two literals are not reported. High, 0.95. Real-world check: 0 hits in the 5,613 files below. |
| CS061 | `print-stack-trace-handler` | reliability | A `catch` block whose only statements are `e.printStackTrace()` (and `System.out` / `System.err` prints): the IDE's placeholder, after which the program carries on as if the call had worked. Not reported in `main` or in test, example and documentation files. Low, 0.7. Real-world check: 0 hits in the files below. |

Not ported, because their premise does not hold or `javac` already enforces it:

* **CS002 unreachable-code**: `javac` rejects a statement after `return`, `throw`, `break` or `continue`.
* **CS003 duplicate-expression** and **CS006 loop-invariant-computation** need to know which calls are pure;
  any method may be overridden.
* **CS007 single-method-class** and **CS011 trivial-wrapper**: one-method classes and delegating methods are how
  Java spells strategies, callbacks and interface implementations.
* **CS013 bare-except** (an empty `catch (Exception e) {}` is still CS017) and **CS014 mutable-default-argument**
  (Java has no default arguments).

## Go

The same rule IDs apply to Go (`.go`), parsed with Tree-sitter (tree-sitter-go 0.25, generics included). A
file the grammar cannot read is a syntax error. 18 rules are implemented, two of them Go's own.

| ID | In Go |
|----|-------|
| CS002 | Statements after `return`, `break`, `continue`, `goto` or `panic(…)` in the same block or `case` (go vet's unreachable check; the compiler accepts them). Scanning stops at a label. Files marked `// Code generated … DO NOT EDIT.` are skipped: lexer generators emit such code on purpose. |
| CS004, CS005, CS015, CS016 | As for Python. Cyclomatic complexity counts `if`, `for`, each `case` (not `default`), `&&` and `\|\|`, as gocyclo does. `a, b int` is two parameters. Functions, methods (named `Type.Method`) and function literals are functions. |
| CS008 | `slices.Contains(xs, v)` / `slices.Index(xs, v)` inside a loop when `xs` is declared as a slice and the loop does not reassign it. Suggests a `map[T]struct{}` built once. |
| CS009 | `for i := 0; i < len(xs); i++` whose body uses `i` only to read `xs[i]`, when `xs` is declared as a slice or array. Strings are skipped: `range` over a string yields runes, not the bytes `s[i]` reads. Writes, `&xs[i]` and `xs[i].field` keep the loop. |
| CS010 | A string variable (declared `string` or initialised with a string literal) grown with `+=` inside a loop and declared outside it. Medium, 0.85. |
| CS012 | `if c { return true } else { return false }` (without an init statement) and `b == true` / `b != false`. |
| CS019, CS020, CS021, CS031 | As for C. CS019 suggests `math.IsNaN(x)`; an `if` with an init statement (`if err := f(); err != nil`) is never merged. |
| CS064, CS065 | As for every language; raw strings (`` `sk-xxxx` ``) count, and a struct field named like a hint (`Placeholder: "…"`) does not. Real-world check: 0 hits in the files below. |
| CS023 | `x := expr` directly followed by `return x` in a function with one unnamed result. |

Rules specific to Go:

| ID | Name | Dimension | What it detects |
|----|------|-----------|-----------------|
| CS062 | `defer-in-loop` | reliability | A `defer` inside a `for` body (not inside a function literal in it): it runs when the function returns, so every file or lock acquired in the loop is held until the loop ends. Not reported when a `break` or `return` follows the `defer` in the same block (it then runs once). Medium, 0.85 (go-critic's deferInLoop). Real-world check: 22 hits in the 1,413 files below, 19 of them in tests (`defer r.Body.Close()` in request loops) and 3 safety-net closes in Prometheus's tools. |
| CS063 | `errors-new-sprintf` | simplicity | `errors.New(fmt.Sprintf(…))` (packages resolved through the file's imports): `fmt.Errorf` does it in one call and can wrap the cause with `%w`. Low, 0.95. Real-world check: 0 hits in the files below. |

Not ported, because the compiler enforces them or Go has no such construct:

* **CS001 unused-variable** and **CS040 unused-import**: the Go compiler rejects both.
* **CS013**, **CS017** and **CS032**: Go has no exceptions; errors are values.
* **CS003**, **CS006**, **CS007**, **CS011** and **CS014**, for the reasons given for Java.
* **CS018 single-iteration-loop** is not ported yet.

Real-world check for both languages: the rules were run over Guava, Apache Commons Lang, TheAlgorithms/Java,
Spring PetClinic, Prometheus, Gin, Cobra and TheAlgorithms/Go (5,613 Java and 1,413 Go files) and their hits were
read by sample; the false positives found (catch variables named `tolerated` in Guava, `Collection` treated as a
list, index loops over strings, generated lexers, `defer` followed by `break`) were fixed before release. 14 Java
files (0.25%) are reported as syntax errors because tree-sitter-java 0.23 does not read type annotations on
varargs (`Object @Nullable ... args`).

## Rules taught by the slop corpus

These rules come from the [slop corpus](../tests/fixtures/slop-corpus/README.md): annotated examples of the
code coding assistants tend to write, each next to a clean rewrite. A pattern became a rule only when it could
be told apart from legitimate code by reading one file; each rule was run over CPython, Django, Flask,
requests, Express, lodash, axios, Next.js, VS Code, Redis, curl, Lua, fmt and nlohmann/json (about 25,000
files) and its hits there were read one by one (for the frequent ones, a sample). The patterns that could not are left to the AI-style
heuristic, never scored, and are listed in the corpus as `heuristic`.

CS064–CS066 were calibrated the same way on a second set of 19,214 files (Django, Flask, requests, httpx, Rich,
FastAPI, scikit-learn, TheAlgorithms Python and C++, Express, axios, lodash, Next.js, VS Code, Redis, curl,
Dear ImGui and LevelDB, tests and vendored code excluded) with `benchmarks/real_world.py`, which counts how
often each rule and signal fires on a directory and lists the hits to read.

| ID | Name | Dimension | Languages | What it detects |
|----|------|-----------|-----------|-----------------|
| CS023 | `redundant-temporary` | redundancy | Python, JS/TS (C/C++ above) | `x = expr` / `const x = expr;` directly followed by `return x` (ruff's RET504). Skipped when the value spans several lines (the name labels it), when `expr` mentions `x`, for annotated or typed declarations, `global` / `nonlocal` names, names captured by a nested function, destructuring, and `using` declarations. Low, 0.6. Real-world check: 229 hits in 7,220 files, read by sample: all relay a value as described; the rule is a style call, hence the low confidence. |
| CS031 | `placeholder-code` | reliability | all | A comment inside a function admitting its code is a stand-in: "In a real application, you would…", "for demonstration purposes", "replace with actual …", "placeholder implementation", "dummy data for now", "simulate API call". Comments outside functions (a deliberate null object's documentation) are not read, and test, example and documentation files (`tests/`, `examples/`, `docs/`, `test_*.py`, `*.test.ts`, `*.spec.js`, …) are skipped. One finding per function (medium, 0.75). Real-world check: 5 hits in 24,893 files, among them a genuine "Simplified patch generation - in a real implementation this would…" in VS Code. |
| CS032 | `useless-catch` | redundancy | Python, JS/TS, C++ | A `try` whose every handler only rethrows what it caught: `except …: raise`, `except … as e: raise e`, `catch (e) { throw e; }` (ESLint's no-useless-catch), `catch (...) { throw; }`. A re-raising handler next to one that does something is kept: it shields that exception from the broader handler. With `finally`, the suggestion keeps `try`/`finally`. In C++ `throw e;` is medium severity: it throws a sliced copy. Low, 0.9. Real-world check: 22 hits in 18,801 files, all handlers that only rethrow (16 in CPython's own tests, which build exception scenarios on purpose; the others in IDLE, `concurrent.interpreters`, Next.js and VS Code). |
| CS033 | `strlen-in-loop-condition` | efficiency | C, C++ | `strlen(s)` / `wcslen(s)` in a `for` / `while` / `do` condition, where `s` is a variable or field the loop does not reassign, increment, truncate (store `'\0'` into) or pass as a pointer to a function that may write it (a `const char *` may be passed anywhere). Medium, 0.9 when the loop writes characters or calls functions the compiler cannot see into, because then the compiler cannot hoist the call (uppercasing a 100,000-character string this way: 71 ms against 0.06 ms with GCC 13 and Clang 18 at -O2); low, 0.6 when the loop only reads memory and calls pure library functions, which optimizing compilers hoist (unoptimized builds still pay O(n²)). Real-world check: 1 hit in 3,076 C/C++ files (CPython's `_io` mode parser), a genuine one. |
| CS034 | `list-as-queue` | efficiency | Python | `xs.pop(0)` or `xs.insert(0, v)` inside a loop, when `xs` is provably a list and is not rebuilt in the loop: each call shifts every other element. Suggests `collections.deque` with `popleft()` / `appendleft()`. Medium, 0.8. Draining 10,000 items: 5.69 ms against 181 µs (`codeslop bench`). Real-world check: 11 hits in 5,473 CPython / Django / Flask / requests files, all front operations on growing lists (Django's alias-promotion queue, minidom's text gathering); most of those lists are short. |
| CS035 | `sort-for-min-max` | efficiency | Python | `sorted(xs)[0]`, `sorted(xs)[-1]`, with `key=` and a literal `reverse=`, when `sorted` is the builtin. Suggests `min` / `max` with the same key, noting the different exception on an empty sequence and, for `[-1]` with a key, which tied item is returned. Low, 0.85. On 10,000 items: 2.06 ms against 153 µs. Real-world check: 6 hits in 5,473 files (Django's app registry, `ensurepip`, CPython tests of `min` / `max` themselves). |
| CS036 | `spread-accumulator` | efficiency | JS/TS | A `reduce` / `reduceRight` callback that returns a copy of its accumulator: `({ ...acc, [k]: v })`, `[...acc, x]` or `Object.assign({}, acc, …)`. Suggests `Object.fromEntries(arr.map(…))` / `arr.map(…)` or mutating the accumulator, which is safe when the initial value is a fresh literal (the suggestion says so only then). Medium, 0.85. Indexing 10,000 objects: 11.9 s against 1.4 ms (Node.js 22). Real-world check: 17 hits in 20,222 Express / lodash / axios / Next.js / VS Code files, all accumulator copies (most over short lists). |
| CS037 | `needless-copy` | efficiency | C++ | A `std::string` or standard container (`vector`, `map`, `unordered_map`, `set`, `list`, `deque`, …) taken by value and only read: a parameter, or a range-for variable over a container of strings or containers (`for (auto w : words)`). "Only read" means every mention is a const member call (`size`, `find`, `begin`, …), an element read (not on maps, whose `[]` inserts), a range-for over it, a comparison, `+` or `<<`, or an argument to such a const member call. Virtual functions and overrides (fixed signatures), `main`, and copies that are modified, moved, returned or passed to other functions are skipped; unqualified `string` / `vector` count only after `using namespace std`. Medium, 0.8 (clang-tidy: performance-unnecessary-value-param, performance-for-range-copy). 1,000 calls over 1,000 strings: 54.7 ms against 0.29 ms (GCC 13 -O2). Real-world check: 0 hits in fmt, nlohmann/json and VS Code's C++; 17 in 597 files of TheAlgorithms/C-Plus-Plus, LevelDB and Dear ImGui, all read-only copies (binary searches copying their vector, edit distances copying both strings). |
| CS038 | `endl-in-loop` | efficiency | C++ | `std::endl` (or `endl` after `using namespace std`) inside a loop body, not inside a lambda in it; one finding per loop. Suggests `'\n'` and one flush after the loop. Low, 0.7: progress output may want each line flushed. 100,000 lines to a redirected `std::cout`: 27.3 ms against 3.35 ms. Real-world check: 77 hits in 1,344 files, 71 of them in TheAlgorithms' printing loops, 5 in nlohmann/json's macro generator (writing to a `stringstream`, where a flush is cheap but useless). |
| CS039 | `redundant-null-check` | redundancy | C, C++ | `if (p) free(p);`, `if (p != NULL) { free(p); p = NULL; }`, `if (p != nullptr) delete p;` / `delete[] p;`: an `if` without `else` whose only work is releasing the pointer it tests (optionally resetting it to null). `free(NULL)` and deleting a null pointer do nothing. Other functions (`fclose(NULL)` is undefined) and guards that test anything else are not reported. Low, 0.9. Real-world check: 6 hits in 2,124 files (CPython, curl, Dear ImGui), all genuine. |
| CS040 | `unused-import` | redundancy | Python | A module-level import whose name never appears in the file (pyflakes' F401). Uses in string annotations and `__all__` count; `import x as x`, `__future__` imports, imports inside `try` (availability checks), `from _accel import …` and `from . import _sub` (re-exports and side-effect imports), lines with `noqa` or "side effect", `__init__.py` and `compat.py` files, and files calling `eval` / `exec` / `globals` / `locals` are skipped. One finding per import statement. Low, 0.85. Real-world check: 47 hits in 3,127 CPython / Django / Flask / requests files, 39 of them in tests; the rest are requests' `compat.py`-style re-exports (now skipped by file name) and an IDLE test template. |
| CS041 | `redundant-conversion` | simplicity | Python | A builtin conversion of a value that already has the type: `int(len(x))`, `str(f"…")`, `str(repr(x))`, `list(sorted(x))`, `bool(x in y)`, `bool(not x)`, `bool(isinstance(…))`; or an inner copy the outer call makes anyway: `sorted(list(x))`, `set(list(x))`, `tuple(list(x))`. `bool(a > b)` is not reported (comparisons may return non-bools in NumPy or SQLAlchemy), nor conversions of literals (tests use `str('x')` to defeat constant folding), nor calls to shadowed builtins. Low, 0.9. Real-world check: 20 hits in 5,473 files, 16 in CPython's tests of the builtins themselves, 4 `sorted(list(…))` in CPython's tools and profiler. |
| CS042 | `async-callback-not-awaited` | reliability | JS/TS | An `async` function passed to `.forEach(…)`, which ignores the promises it returns (the loop ends before the work, steps race, failures become unhandled rejections), or used as a `new Promise(async …)` executor (ESLint's no-async-promise-executor). Suggests `for…of` with `await` or `await Promise.all(xs.map(…))`. Medium, 0.8 / 0.85. Real-world check: 15 hits in 20,222 files: VS Code's notebook multi-cursor undo and redo (`forEach(async element => await element.undo())`, so the undos are not sequenced), a Next.js test whose assertions run after it ends, and 7 async executors. |
| CS043 | `request-without-timeout` | reliability | Python | A `requests.get/post/put/patch/delete/head/options/request(…)` call (module imported as `requests` or the functions imported from it) without `timeout=` and without `**kwargs` that could carry one. `requests` waits forever by default (Bandit B113, ruff S113). Test files are skipped. Medium, 0.85. Real-world check: 2 hits outside tests in 6,715 files (CPython's `PCbuild/urlretrieve.py`, Django's translation script), both genuine. |
| CS064 | `elided-code` | reliability | all | A comment on its own line standing in for code that was left out: `# ... existing code ...`, `// ... rest of the implementation`, `/* ... other methods ... */`, `# ... same as before`, `# rest of the code remains unchanged`, `// code omitted for brevity`. Code generators abbreviate what they do not rewrite; pasted back whole, the snippet silently drops that code. The comment must be short (90 characters) and, except for "omitted for brevity", start with `...` / `…`; trailing comments, comments inside doc blocks (a JSDoc example) and test, example and documentation files are not read. One finding per comment (medium, 0.85). Real-world check: 0 hits in 19,214 files (Django, Flask, requests, httpx, Rich, FastAPI, scikit-learn, TheAlgorithms, Express, axios, lodash, Next.js, VS Code, Redis, curl, Dear ImGui, LevelDB); the look-alikes found while calibrating ("// ...otherwise use results directly" in jQuery, "// ...other user-data-derived paths should…" in VS Code) are in the tests. |
| CS065 | `placeholder-credential` | reliability | all | A string literal that holds the place of a secret: `"your_api_key_here"`, `"YOUR-SECRET-KEY"`, `"your-secret-key-change-in-production"`, `"<your API key>"`, `"{YOUR_TOKEN}"`, `"your api key here"`, `"sk-xxxx"` / `"sk_test_your…"`, `"ghp_xxxxxx"`. Only identifier-like values (`your_…_key`), bracketed ones and ones ending in "here" count, so UI text such as "Enter your password" or "Your API key is invalid" is not reported; neither are values assigned to or passed as a `placeholder`, `hint`, `label`, `help`, `example`, … (a form field's hint text), docstrings, or test, example and documentation files. Suggests reading the secret from the environment. Medium, 0.85. Real-world check: 1 hit in 19,214 files, a genuine `"<Your BBC News API key goes here>"` in TheAlgorithms; VS Code's `input.placeholder = 'MY_API_KEY'` (a hint) led to the `placeholder` exclusion. |
| CS066 | `redundant-length-guard` | simplicity | Python, JS/TS | An `if` without `else` whose test is `len(xs) > 0` / `!= 0` / `>= 1` / `0 < len(xs)` / `len(xs)` (`xs.length > 0`, `!== 0`, … in JavaScript) and whose only statement is a loop over that same `xs` (`for x in xs`, `for (const x of xs)`, `xs.forEach(…)`, `for (let i = 0; i < xs.length; i++)`): the loop already runs zero times when `xs` is empty, and `len()` / `.length` fail on `None` just as the loop does. `xs` must be a name or attribute chain (a call could return something else the second time); `if xs:` (also a `None` guard), `xs?.length` (also an `undefined` guard), loops with `else`, and guards that do anything besides the loop are not reported. Low, 0.9. Real-world check: 25 hits in 19,214 files (21 in VS Code, 4 in Next.js), all a length test wrapping only a loop over the same array. |

## C lab rules

The mistakes that come up most in programming-course lab work: pointers, arrays (1D and 2D), `scanf`, memory and
files. They use the same rules as every C rule here: one file, no preprocessor, and no claim without proof in the
file (a size counts only when it is a literal or a numeric `#define`; a type only when a plain declaration says
it). Their good side is strengths GP006–GP008 ([strengths.md](strengths.md)); `--learn` explains each one in
English and Indonesian, and `--fix` repairs the ones marked *fix*.

| ID | Name | Languages | What it detects |
|----|------|-----------|-----------------|
| CS044 | `array-index-out-of-bounds` | C, C++ | A counted `for` loop (`i = a; i < b` or `i <= b`, step ±1, counter not changed in the body) whose counter, or counter ± a constant, indexes a dimension of a local or global array past its declared size or below 0: `for (i = 0; i <= N; i++) a[i]`, `for (i = 1; i <= 5; i++)` on `a[5]`, `m[i][j]` with `j <= 4` on `m[3][4]`, `a[i + 1]` with `i < N`. Accesses inside an `if` / `?:` / `&&` that tests the counter are skipped. Also a constant index past the end or negative (`a[5]` on `int a[5]`); `&a[N]` (one past the end) and `sizeof a[N]` are legal. One finding per loop and array. High, 0.95. |
| CS045 | `uninitialized-variable` | C, C++ | A local scalar, pointer or counting array declared without an initialiser whose first later mention reads it: `sum += x`, `count++`, `*p = 1`, `cnt[c]++`, `x` passed by value to a library function or (in C) to a function defined in the file, `strlen(s)` on a `char` array. Any store first (`=`, `&x`, passing the array to a function that may fill it, `std::cin >> x`) silences it, and so does a read inside a loop that later assigns the variable (`prev`), unless the read is itself an accumulation. Calls to unknown functions are not reads: they may be macros that assign. Functions with `goto` are skipped. High, 0.9 (arrays 0.85). |
| CS046 | `format-argument-mismatch` | C, C++ | With a literal format: `scanf` given a variable instead of its address (`scanf("%d", n)`, *fix*: add `&`); `%f` / `%e` / `%g` into a `double` without `l`, or `%lf` into a `float` (*fix*: adjust the format); `%d` into a `float` / `double` and `%f` into an integer; `&name` for `%s` on a `char` array (low, *fix*: drop `&`). `printf`-family: `&x` for a value (*fix*: drop `&`), `%d` / `%c` for a floating variable, `%f` for an integer variable, `%s` for a scalar. Only variables whose plain declaration is in the file are checked; `*` widths are followed. High, 0.9–0.95. |
| CS047 | `resource-leak` | C, C++ | `malloc` / `calloc` / `realloc` / `strdup` / `strndup` stored in a local pointer that is never `free`d, or `fopen` / `tmpfile` never `fclose`d, and that does not leave the function: not returned, stored elsewhere, passed to a function other than the C library's borrowing ones (`printf`, `strcpy`, `fread`, …), or its address taken. Medium, 0.85; in `main` low, 0.7 (the system reclaims it at exit). Real-world check: 9 hits in 428 TheAlgorithms/C files, all genuine (LeetCode solutions that never free a scratch array, a node constructor that forgets to `return` its node). |
| CS048 | `return-local-address` | C, C++ | `return buf;` of a local non-`static` array, or `return &x;` / `return &a[i];` of a local or parameter. High, 0.95. |
| CS049 | `sizeof-array-parameter` | C, C++ | `sizeof a` where `a` is an array parameter (`int a[]`, which is a pointer), or `sizeof(p) / sizeof(p[0])` on a pointer. A size argument of `fgets` / `snprintf` is left to CS029. High, 0.95. |
| CS050 | `string-compared-with-operator` | C, C++ | `==` / `!=` between a string literal and, in C, any non-literal (`s == "yes"`), or in C++ a `char` array or pointer; or between two `char` arrays (two distinct arrays never share an address). A pointer compared with an array (`end == buffer`) is not reported: it may point into it. *Fix*: `strcmp(a, b) == 0` (adds `<string.h>`). High, 0.95. |
| CS051 | `assignment-in-condition` | C, C++ | The condition of an `if` / `while` / `for` / `do` is exactly `x = <constant>` (number, character, `NULL`, `true` / `false`). `while ((c = getchar()) != EOF)` and doubled parentheses `if ((x = f()))` are idioms and not reported. *Fix*: `=` → `==`. High, 0.9. |
| CS052 | `integer-division` | C, C++ | `a / b` where both sides are integer-typed (integer literals, `char` literals, integer variables or array elements, and `+ - * % /` of those) and the quotient is stored by `=` or an initialiser in a `float` / `double` variable, or returned from a `float` / `double` function. *Fix*: `(double)a / b`. Medium, 0.8. Real-world check: 3 hits in 1,118 curl files and 428 TheAlgorithms/C files: a millisecond timeout converted to seconds as `timeout_ms / 1000`, a median of two ints, and an exact Catalan-number quotient (the one false positive). |
| CS053 | `empty-statement-body` | C, C++ | `if (c);` without `else`, and `for (...);` / `while (...);` directly followed by a `{ ... }` block, which then runs once. `while (*p++);` alone is a deliberate empty loop. *Fix* (when a block follows): remove the `;`. High, 0.9. |
| CS054 | `switch-fallthrough` | C, C++ | A `case` with statements whose last one does not leave the case (`break`, `return`, `continue`, `goto`, `throw`, `exit()`, `abort()`, or an `if` / `else` both of whose branches do), followed by another `case`. Empty cases (`case 3: case 4:`), cases with a comment mentioning "fall", `[[fallthrough]]`, branches that leave on some paths, and cases containing `#if` or labels are skipped. Medium, 0.8. |
| CS055 | `use-after-free` | C, C++ | After `free(p);` (a plain variable, a statement in a block), the first later mention of `p` in the same block is a use (`p[0]`, `*p`, an argument) or another `free(p)`; `p = p->next` counts as a use. `p = NULL;` / `p = malloc(...)`, NULL tests and `sizeof` do not. Functions with `goto` are skipped. High, 0.9. |
| CS056 | `void-main` | C | `void main(...)`. *Fix*: `int main` (not when the body has `return;`). Low, 0.95. |
| CS057 | `fflush-stdin` | C, C++ | `fflush(stdin)`, undefined behaviour in standard C. Medium, 0.9. |

Real-world check for the whole set, false positives removed during development: on 84 lab files from a first-year
C course, 3 hits, all genuine (`while (x = 10)`, `scanf("%s", &temp)`, `strlen` of a buffer before anything was
read into it); 0 hits in 372 TheAlgorithms/C-Plus-Plus files, Lua's 68 files and jq's 81; 1 in curl's 1,118
(the timeout above); 13 in TheAlgorithms/C's 428 (the leaks and divisions above, `void main`, and an `uint16_t V`
passed to a function before it is ever set).

## Thresholds

Configured through `codeslop_engine.EngineConfig`:

| Setting | Default |
|---------|---------|
| `max_nesting_depth` | 4 |
| `max_cyclomatic_complexity` | 10 |
| `long_function_lines` | 50 |
| `max_parameters` | 6 |
| `max_source_bytes` | 1,000,000 |

## Design principles for rules

* **Prefer silence to a false positive.** Rules bail out when they cannot prove
  their claim. For example, CS001 skips functions that call `locals()`, `eval`
  or `exec`, and CS003 ignores expressions containing arbitrary calls (which may
  have side effects) or names that are reassigned.
* **Confidence is honest.** It is lower where intent is plausible (an unused
  unpacking target, a single-method class that may grow).
* **Every finding is actionable.** The suggestion says what to change.
