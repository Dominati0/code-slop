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
