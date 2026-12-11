# Automatic fixes (`--fix`)

```bash
codeslop analyze lab.c --fix          # show what would change, as a diff, then ask before writing
codeslop analyze lab.c --fix --yes    # write the fixes without asking
codeslop analyze lab.c --fix -f json  # the edits as JSON (for editors); nothing is written without --yes
```

Code Slop only fixes a finding when the repair is mechanical and everything it depends on is visible in the
file. Every other finding keeps its written suggestion. After planning the fixes the engine re-analyses the
fixed code: if it no longer parses, nothing is changed. For C and C++ the CLI also runs the installed compiler
with `-fsyntax-only` on both versions (when one is installed); if the original compiles and the fixed version
does not, nothing is changed. The CLI writes a file only after you answer `y`, or with `--yes`.

| Rule | Fix | Only when |
|---|---|---|
| CS028 `scanf("%s", buf)` | adds the width: `%49s` for `char buf[50]` | `buf` is an array whose size is declared in the file (a number or a `#define`) |
| CS028 `gets(buf)` | `fgets(buf, sizeof buf, stdin);` then strips the newline (`buf[strcspn(buf, "\n")] = '\0';`) | `gets` is a statement on its own and `buf` is a declared array |
| CS028 `sprintf(buf, …)` | `snprintf(buf, sizeof buf, …)` | `buf` is a declared array |
| CS028 `strcpy(buf, s)` / `strcat(buf, s)` | `snprintf(buf, sizeof buf, "%s", s)` / `strncat(buf, s, sizeof buf - strlen(buf) - 1)` | `buf` is a declared array and the result is not used |
| CS029 width or size too large | `%99s` → `%49s`; `fgets(buf, 100, …)` → `fgets(buf, sizeof buf, …)` | as reported |
| CS033 `strlen` in a loop condition | `size_t len = strlen(s);` before the loop, `len` in the condition | the loop provably keeps the length: it writes nothing, or only non-zero characters (`s[i] = toupper(s[i])`) |
| CS038 `std::endl` in a loop | `'\n'` | — |
| CS039 `if (p) free(p);` | `free(p);` | the `if` holds no comments |
| CS025 unused `#include` | removes the line | no other fix needs the header |
| CS013 bare `except:` | `except Exception:` | the handler does not re-raise (`except: cleanup(); raise` is deliberate) |
| CS035 `sorted(xs)[0]` | `min(xs)` (`max` for `[-1]` or `reverse=True`) | not `sorted(xs, key=…)[-1]`: with ties it picks a different element than `max` |
| CS040 unused import | removes the name, or the line | the import is on one line |
| CS041 redundant conversion | `int(len(x))` → `len(x)`, `list(sorted(x))` → `sorted(x)` | — |

Some fixes change behaviour on purpose, and the CLI prints a note under each one: a bounded read cuts a long
word at the buffer size instead of overflowing it, `min()` raises `ValueError` instead of `IndexError` on an empty
list, `'\n'` no longer flushes every line. When a fix needs a header (`strcspn` needs `<string.h>`), it is
added.

Before this shipped, the fixer ran over Lua, jq, cJSON, kilo, tiny-regex-c, TheAlgorithms/C, Flask and requests:
123 fixes, every one of which removed its finding; every C file that compiled before still compiled after.

## Measuring the effect (`--prove`)

```bash
codeslop analyze slow.py --fix --prove                         # Python: each function a speed fix touched
codeslop analyze lab.c --fix --prove --prove-input big.txt     # C/C++: the whole program, on this input
```

`--prove` runs the original and the fixed code on the same input and prints the speedup and whether the output
stayed the same. It runs only for fixes about speed (efficiency rules, and CS041).

- **Python**: each top-level function a fix touched that takes one argument is benchmarked in the sandbox
  (the same one as `codeslop bench`), with the first generated input it accepts (`list[int]`, `sorted
  list[int]`, `list[str]`, `str`, `int`) at n = 1,000, 10,000 and 100,000. Other functions are listed as not
  measured, with the reason; `codeslop bench` can measure them with an input you choose.
- **C and C++**: both versions are built with `-O0` (as a lab build usually is) and run 5 times each on the
  `--prove-input` file as standard input (empty by default), under a CPU, memory and 10-second limit. Runs under
  20 ms are mostly process start-up, so they are reported as too fast to tell apart: give a larger input.

Example: `strlen` in the loop condition of a program that counts spaces in a 90 KB line went from 61.7 ms to
3.05 ms (20×) with the same output. A measurement is evidence on one machine and one input, not a proof.

## In JSON

With `--fix` each report gets a `fixes` object: `applied` lists each fix with its `rule_id`, `line`, `title`,
`note`, `resolved` (its finding is gone after re-analysis) and `edits`, each a replacement of the text between
`start` and `end` (1-based line and column, counted in characters, in the original file) by `text`.
`score_before` and `score_after` give the effect on the score; `rejected` says why nothing was applied. With `--prove`, `proofs` lists each measurement (`target`, `ok`, `speedup`, `same_output`, `original_ns`, `fixed_ns`, `detail`).

From Python: `codeslop_engine.fixes.fix_source(source, filename=...)` returns the same result.
