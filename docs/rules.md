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
| CS008 | `list-membership-in-loop` | efficiency | `x in some_list` inside a loop, when `some_list` is provably a list. |
| CS009 | `range-len-indexing` | readability | `for i in range(len(xs))` with `xs[i]` in the body. |
| CS010 | `string-concatenation-in-loop` | efficiency | A string built with `+=` inside a loop. |
| CS011 | `trivial-wrapper` | simplicity | A function that only forwards its parameters, unchanged, to another call. |
| CS012 | `redundant-boolean` | simplicity | `if c: return True else: return False`, or `x == True`. |
| CS013 | `bare-except` | reliability | `except:` with no exception type. |
| CS014 | `mutable-default-argument` | reliability | `def f(x=[])` and similar shared mutable defaults. |
| CS015 | `long-function` | readability | A function longer than the line limit. |
| CS016 | `too-many-parameters` | simplicity | More parameters than the limit (`self`/`cls` excluded). |
| CS017 | `silenced-exception` | reliability | An exception handler whose body is only `pass` or `...`. |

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
better. Seven rules are implemented for C and ten for C++.

| ID | In C / C++ |
|----|------------|
| CS001 | A local of a primitive type (`int`, `size_t`, `char *`, arrays of them) declared in a function and never read. Objects of class type are skipped (their constructor or destructor may be the point, as with `std::lock_guard`), and so are references, `extern`, `[[maybe_unused]]` / `__attribute__((unused))`, names starting with `_`, and functions with inline assembly. `(void)x;` counts as a read. |
| CS002 | Statements after `return`, `break`, `continue`, `goto` or `throw` in the same block or `case`. Scanning stops at a label or `case` (a jump target) and at a preprocessor directive; declarations without an initialiser and type definitions are not dead code. |
| CS004, CS005, CS015, CS016 | As for Python. Cyclomatic complexity counts `if`, loops, `case` with a value (not `default`), `catch`, `?:`, `&&` and `\|\|` (and `and` / `or`). `(void)` is an empty parameter list. Methods, out-of-line `Class::method` definitions and lambdas are functions. |
| CS008 (C++) | `std::find` / `std::count` over `v.begin(), v.end()` inside a loop, when `v` is a local or parameter declared as `std::vector`, `std::deque` or `std::list` and is not rebuilt inside the loop. Suggests a `std::unordered_set`. |
| CS009 (C++) | `for (size_t i = 0; i < v.size(); ++i)` whose body uses `i` only to read `v[i]`; suggests a range-for. Writes, `&v[i]` and other uses of `i` keep the loop. |
| CS012 | `if (c) return true; else return false;` and `c ? true : false`. The suggestion keeps the condition when it is already a comparison, and otherwise converts it explicitly (`static_cast<bool>(c)` in C++, `(c) != 0` in C). `x == true` is not reported: for an integer it is not the same as `x`. `if constexpr` is skipped. |
| CS017 (C++) | An empty `catch` block, including `catch (...) {}`. Lower confidence when the block contains a comment. |

Not ported, because their premise does not hold in C or C++:

* **CS003 duplicate-expression** and **CS006 loop-invariant-computation** need to
  know which calls are pure, and any call may be a macro.
* **CS007 single-method-class**: function objects with one `operator()` or
  `run()` are idiomatic C++.
* **CS010 string-concatenation-in-loop**: `std::string::operator+=` appends in
  amortised O(1).
* **CS011 trivial-wrapper**: thin wrappers are how C keeps a stable ABI and how
  headers expose inline APIs.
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
