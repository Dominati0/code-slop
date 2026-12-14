# Slop corpus

Annotated examples of the code that coding assistants (and people in a hurry) tend to write, each next to a
clean rewrite. The corpus is what Code Slop's rules and its AI-style heuristic are checked against: every
entry says **why** the code is slop, **how** to fix it, and **how** Code Slop detects it.

Nothing here claims who wrote a piece of code. These patterns are common in generated code, but people
write them too, and a finding is about the code, never its author.

This file is generated from `corpus.json` by `uv run python benchmarks/slop_corpus.py --readme`.

## Layout

```
slop-corpus/
  corpus.json              # the index below, machine-readable (the tests read it)
  <language>/<entry>/
    slop.<ext>             # the pattern, written the way it shows up in practice
    clean.<ext>            # the same behaviour, written plainly
```

Each entry in `corpus.json` has `why`, `fix`, a `category` and a `detection`:

| Detection | Meaning |
|---|---|
| `rule` | The static rules listed in `rules` fire on `slop` and not on `clean` (enforced by `tests/integration/test_slop_corpus.py`). |
| `planned` | A rule is being written for it. |
| `estimate` | No rule: the pattern shows up in the per-function complexity estimate (for example O(n²)) rather than as a finding, because a rule could not tell it from legitimate code. |
| `heuristic` | Only a stylistic signal (`signals`), reported by the AI-style assessment as uncertain and never part of the quality score. |

Categories: `slop` (noise, ceremony, placeholder code), `efficiency` (work that a simple rewrite avoids) and
`reliability` (code that fails in ways the slop version hides).

Score the whole corpus with:

```bash
uv run python benchmarks/slop_corpus.py
```

## Index


### Python

| Entry | Category | Why it is slop | Fix | Detected by |
|---|---|---|---|---|
| [Placeholder implementation shipped as real code](python/placeholder-implementation/) | slop | Comments such as 'In a real application, you would…' and 'For demonstration purposes' admit the function is a stub, yet it returns hard-coded mock data and reports success. Callers cannot tell the feature is missing. | Implement the behaviour (here: take the database and mailer as parameters and use them), or fail loudly with NotImplementedError until it exists. Never return fake success. | CS031 |
| [Comments that restate every line](python/restating-comments/) | slop | Every comment repeats the statement under it ('# Increment the count' above 'count += 1') and the docstring repeats the signature. The comments add reading time and no information, and the loop re-implements sum() and len(). | Delete comments that say what the code says; keep the ones that say why (here: why an empty list gives 0). Use the built-ins. | CS023; heuristic: restating-comment, boilerplate-docstring |
| [Assign to a variable only to return it](python/redundant-temporary/) | slop | 'result = expr' immediately followed by 'return result' adds a name that carries nothing. | Return the expression directly. | CS023 |
| [try/except that only re-raises](python/useless-try-except/) | slop | A handler whose whole body is 'raise' or 'raise e' changes nothing except adding indentation (and 'raise e' adds a misleading traceback line). | Remove the try/except; let the exception propagate. Catch only where you can handle or add context ('raise ConfigError(...) from e'). | CS032 |
| [Imports nobody uses](python/unused-imports/) | slop | os, sys, json, logging and half of typing are imported 'just in case'. Unused imports slow start-up, mislead readers about dependencies and hide the ones that matter. | Import only what the module uses. | CS040 |
| [Converting a value to the type it already has](python/redundant-conversion/) | slop | int(len(x)), list(sorted(x)) and str(f'...'): the inner expression already returns that type, so the call only costs a function call or a copy. bool(count > 0) is just as redundant here, but it is left to review: for NumPy arrays or SQLAlchemy columns `>` does not return a bool. | Drop the outer conversion. | CS041 |
| [Validation manager with a pyramid of ifs](python/enterprise-validation/) | slop | A class with one method, five nested ifs each with an else that repeats 'is_valid = False', and 'if is_valid == True: return True else: return False'. | One function returning one boolean expression. | CS004, CS007, CS012 |
| [Deduplicate with 'not in list'](python/dedupe-membership/) | efficiency | 'item not in seen' scans the whole list each time: O(n²) for n items. | dict.fromkeys(items) (keeps order) or a set for membership: O(n). | CS008 |
| [Build a string with += in a loop](python/string-building/) | efficiency | Each += may copy the whole string so far: quadratic in the worst case, and str(item) + ',' allocates temporaries on top. | ','.join(map(str, items)). | CS010 |
| [Sort the same list on every iteration](python/sort-in-loop/) | efficiency | sorted(items) does not depend on the loop variable, yet runs n times: O(n² log n). | Compute the median once before the loop: O(n log n). | CS006 |
| [Sort only to take the first or last element](python/sorted-for-min-max/) | efficiency | sorted(xs)[0] sorts (O(n log n)) and copies the list to read one element; doing it twice sorts twice. | min(xs) / max(xs) (with the same key=) is one O(n) pass with no copy. | CS035 |
| [Use a list as a FIFO queue with pop(0)](python/pop-front-queue/) | efficiency | list.pop(0) shifts every remaining element: draining n items costs O(n²). | collections.deque with popleft() is O(1); or iterate directly when nothing is appended. | CS034 |
| [Count frequencies with list.count in a loop](python/count-in-loop/) | efficiency | items.count(item) scans the whole list for every item: O(n²). | collections.Counter(items): one pass. | CS008 |
| [Nested loops to find a pair](python/pair-search/) | efficiency | Comparing every pair is O(n²) when a set of seen values answers the question in one pass. | Keep a set of seen numbers and test target - n: O(n) time, O(n) memory. | CS009; complexity estimate |
| [HTTP call without a timeout, errors printed and swallowed](python/request-without-timeout/) | reliability | requests waits forever by default, so one unresponsive server hangs the caller; and `except Exception: print(...); return None` turns every failure, including bugs, into a None the caller has to guess about. | Pass timeout=, let the exception reach a caller that can handle it, and take the session as a parameter. | CS043 |
| ['# ... existing code ...' pasted in as if it were code](python/elided-code/) | slop | A chat answer or code generator abbreviates the parts it did not rewrite ('# ... existing code ...', '# ... rest of the implementation', '# ... other methods ...'), and the snippet is pasted in whole. What the comment stood for is gone: save() no longer writes the order's items, find() never loads them, and the class lost its other methods. Nothing fails until those paths run. | Merge the snippet into the real file instead of replacing it, or write the missing part. If it is genuinely not written yet, raise NotImplementedError so the gap cannot pass for working code. | CS064 |
| [Placeholder API keys and passwords in the source](python/placeholder-credentials/) | reliability | OPENWEATHER_API_KEY = 'your_api_key_here' cannot authenticate, so the first real call fails far from this line; and the natural fix, pasting the real key over the placeholder, commits a secret to version control. | Read secrets from the environment (or a secrets manager) and fail with a clear message when one is missing. | CS065 |
| ['if len(xs) > 0:' around a loop over xs](python/redundant-length-guard/) | slop | A for loop over an empty list runs zero times, so the length test only adds a branch and an indentation level (and len() fails on None exactly like the loop would). The counter beside it re-computes len(subscribers). | Drop the if and dedent the loop. | CS066 |
| [Comments written to the reader of a tutorial](python/chatty-comments/) | slop | 'Feel free to adjust the column names as needed', 'You can customize this to fit your specific needs', 'Make sure to replace the path below with your own file' and an 'Example usage:' block address someone following a tutorial, not the next maintainer. They describe no decision about this code, and the hard-coded demo path ships with the module. | Delete the advice; keep comments that explain a decision. Take the input path from the command line (or remove the demo block). | heuristic: chatty-comments, example-usage |

### JavaScript

| Entry | Category | Why it is slop | Fix | Detected by |
|---|---|---|---|---|
| [Mock data behind a real-looking API](javascript/placeholder-implementation/) | slop | 'TODO: Replace with actual API call' and 'mock implementation for demonstration purposes': the function returns invented data and a fake transaction id. | Call the real client (injected, so it can be tested), or throw until it exists. | CS031 |
| [const x = …; return x;](javascript/redundant-temporary/) | slop | A variable declared only to be returned on the next line. | Return the expression; an arrow function can then use an expression body. | CS023 |
| [catch that only rethrows](javascript/useless-catch/) | slop | catch (error) { throw error; } does nothing (ESLint: no-useless-catch). | Remove the try/catch, or keep try/finally when there is a finally block. | CS032 |
| [Spread the accumulator inside reduce](javascript/reduce-spread/) | efficiency | ({ ...acc, [k]: v }) and [...acc, x] copy the whole accumulator on every step: O(n²) time and garbage. | Object.fromEntries(arr.map(...)), arr.map(...), or mutate the accumulator you created. | CS036 |
| [Deduplicate with includes in a loop](javascript/dedupe-includes/) | efficiency | tags.includes(tag) scans the array each time: O(n²). | new Set(...) does it in one pass. | CS008 |
| [Booleans converted to booleans](javascript/redundant-boolean-conversion/) | slop | cond ? true : false, Boolean(a === b) and if (x) return true; else return false; all wrap a value that is already a boolean. | Return the condition. | CS012 |
| [JSDoc and line comments that narrate the code](javascript/restating-comments/) | slop | The JSDoc repeats the name, and each comment narrates the next line. The loop re-implements filter(). | users.filter(u => u.active); comment only what is not obvious. | heuristic: restating-comment, boilerplate-docstring |
| [Array.find inside map (a nested-loop join)](javascript/find-in-map/) | efficiency | authors.find runs for every post: O(posts × authors). | Build a Map from id to author once: O(posts + authors). | complexity estimate |
| [forEach with an async callback; async Promise executor](javascript/async-foreach/) | reliability | forEach ignores the promises its callback returns: 'All records saved' is logged before any insert finishes, and a failed insert is an unhandled rejection. The async executor loses errors (a missing file never rejects the promise). | await Promise.all(records.map(...)) (or for...of with await when the inserts must run in order); make the function async instead of wrapping it in new Promise. | CS042 |
| ['sk_test_your_secret_key_here' and '<YOUR SENDGRID API KEY>'](javascript/placeholder-credentials/) | reliability | Placeholder secrets in a config object and a client constructor: the code cannot run as written, and filling the values in puts the real keys in the repository. | Read each secret from process.env and throw at start-up when one is missing. | CS065 |
| ['if (xs.length > 0)' around a loop over xs](javascript/redundant-length-guard/) | slop | forEach and for...of over an empty array do nothing, so the length test is dead weight; it also suggests the empty case needs special handling when it does not. | Remove the if; keep the loop (or use reduce for a sum). | CS066 |
| [catch that logs the error and returns null or []](javascript/swallowed-error/) | reliability | Every failure, including a 500 response, a network error or a bug, becomes null or an empty list that the caller cannot tell from 'no such user' or 'no orders'. The console line is the only trace. fetch() does not reject on HTTP errors at all, so a 404 page is parsed as the user. | Check response.ok, let errors propagate to a caller that can show or retry them, and share one helper instead of repeating the try/catch. | CS023; heuristic: swallowed-exception |

### TypeScript

| Entry | Category | Why it is slop | Fix | Detected by |
|---|---|---|---|---|
| [Interface + Manager class for one function](typescript/service-manager-class/) | slop | An I-prefixed config interface and a class with a constructor and one method, wrapping a template string. | A function with two parameters. | heuristic: single-use-class, generic-name |
| [any everywhere, then casts](typescript/any-and-casts/) | slop | Every value is typed any and cast again, which turns the type checker off; the index loop and the three-way null/undefined/'' test re-implement filter and truthiness. | Declare the shape once (interface User) and use flatMap/filter. | CS009; heuristic: any-cast |
| [await in a loop for independent requests](typescript/sequential-await/) | efficiency | Each request waits for the previous one although they do not depend on each other: total latency is the sum instead of the max. | Promise.all(ids.map(...)) when the calls are independent and the server can take them concurrently. | heuristic: await-in-loop |
| ['// ...existing code...' left in route handlers](typescript/elided-code/) | slop | The GET handler lost its 404 branch, the POST handler its body ('// ... same as before'), and '// ... other routes ...' replaced the rest of the router. The file compiles and the routes return 200 with nothing done. | Restore the code the comments stand for (merge the snippet instead of replacing the file). | CS064 |

### C

| Entry | Category | Why it is slop | Fix | Detected by |
|---|---|---|---|---|
| [The enterprise calculator](c/enterprise-calculator/) | slop | The reference case: banner comments over every function, loops that run once, temporaries copied into temporaries, a validation pyramid, number == number, recomputation as 'verification', unused includes, macros and configuration, and sprintf into a buffer only to strcpy it out. | Three operations in a table and one loop (clean.c is 30 lines). | CS001, CS012, CS015, CS018, CS019, CS020, CS021, CS022, CS023, CS024, CS025, CS026, CS027, CS028 |
| [strlen in the loop condition](c/strlen-in-loop-condition/) | efficiency | strlen walks the whole string on every iteration, so a loop over a string of length n costs O(n²). | Loop until the terminating '\0' (or compute the length once before the loop). | CS033 |
| [if (p != NULL) free(p);](c/null-check-before-free/) | slop | free(NULL) is defined to do nothing (C89 onwards), so the test adds a branch and no safety. (Here the last test is also too late: buf was dereferenced above.) | Call free(p) unconditionally. | CS039 |
| [Dummy values marked 'for demonstration purposes'](c/placeholder-implementation/) | slop | The comments say the logic is not implemented; the function returns a constant and reports success. | Implement it against the real device/file, returning an error code on failure. | CS031 |
| [malloc without a NULL check, sizeof(char), strcpy](c/unchecked-malloc/) | reliability | The result of malloc is written through immediately; on failure that is a NULL dereference. sizeof(char) is 1 by definition, and the cast of malloc's result is unnecessary in C. | Test the pointer, compute the size once, and memcpy the known length. | CS028, CS030 |
| [Result struct with success and error_code flags](c/success-flag-boilerplate/) | slop | A struct whose fields are all initialised, overwritten with the same values and returned from both branches of an if/else: three assignments per outcome where C's convention is one return code. | Return an int status and write the value through a pointer. | heuristic: success-flag-struct |
| [realloc by one element per append](c/realloc-grow-by-one/) | efficiency | Growing by one element each time may copy the whole array on every append: O(n²) copying. | Allocate the upper bound once (here n), or grow geometrically (double the capacity). | heuristic: realloc-by-one |

### C++

| Entry | Category | Why it is slop | Fix | Detected by |
|---|---|---|---|---|
| [Containers passed and iterated by value](cpp/pass-by-value-copies/) | efficiency | std::vector<std::string> words and for (auto word : words) copy every string twice per call; the map and key parameters are copied too, though only read. | Take const& parameters and iterate with const auto&. | CS037 |
| [std::endl in a loop](cpp/endl-in-loop/) | efficiency | std::endl flushes the stream on every line; for a file or pipe that is a system call per line. | Write '\n' and let the stream flush when it needs to. | CS038 |
| [catch that only rethrows](cpp/useless-catch/) | slop | catch (...) { throw; } does nothing, and catch (const std::exception& e) { throw e; } is worse: it throws a copy sliced to std::exception, losing the real type. | Remove the try/catch (or use throw; when you really must rethrow). | CS032 |
| [std::find inside a loop](cpp/find-in-loop/) | efficiency | A linear search of b for every element of a: O(\|a\|·\|b\|). | Put b in a std::unordered_set once: O(\|a\| + \|b\|). | CS008 |
| [A singleton manager around one function](cpp/manager-singleton/) | slop | A class with a private constructor, deleted copies and getInstance(), all to call std::cout once. | A free function. | heuristic: single-use-class, generic-name |
| ['// ... rest of the implementation ...' in a member function](cpp/elided-code/) | slop | count() returns 0 for every name because its body was elided, and '// ... other methods omitted for brevity' hides that the class has no remove(). It compiles, so nothing points at the gap. | Write the body (here: a lookup over the parallel vectors) or fail explicitly. | CS064 |

### Java

| Entry | Category | Why it is slop | Fix | Detected by |
|---|---|---|---|---|
| [Strings compared with ==](java/string-reference-comparison/) | reliability | `answer == "yes"` compares object references. It passes a quick test with literals, which the compiler interns, and fails for the same text read from the user, so the menu never starts. | Compare contents with `"yes".equals(answer)` (literal first, so a null answer is simply false). | CS060 |
| [Exception printed and swallowed](java/print-stack-trace/) | reliability | The IDE-generated `e.printStackTrace()` prints the error and carries on: `load` returns null as if the file were empty, and the caller crashes later, far from the cause. | Decide what the failure means: return the result directly and rethrow the exception wrapped with context. | CS061 |
| [String built with += in a loop](java/string-concat-in-loop/) | efficiency | Each `+=` copies the whole line built so far into a new String, so joining n cells is O(n²) time and garbage. | Append to a `StringBuilder` and call `toString()` once. | CS010 |
| [List.contains inside a loop](java/list-contains-in-loop/) | efficiency | `banned.contains(user)` scans the whole list for every user: O(users × banned). | Build a `HashSet` from the list once, before the loop; each lookup is then O(1) on average. | CS008 |
| [Placeholder implementation shipped as real code](java/placeholder-implementation/) | slop | The comments admit the method is a stand-in, yet it prints and reports a successful payment. Callers cannot tell that no money moved. | Inject the real gateway and use it, or throw `UnsupportedOperationException` until it exists. | CS031 |

### Go

| Entry | Category | Why it is slop | Fix | Detected by |
|---|---|---|---|---|
| [defer inside a loop](go/defer-in-loop/) | reliability | `defer f.Close()` runs when `CountLines` returns, not after each file, so every file stays open until the loop ends; with enough paths the process runs out of file descriptors. | Move the per-file work into its own function, where `defer` closes each file in time (and the scanner's error is returned). | CS062 |
| [errors.New(fmt.Sprintf(...))](go/errors-new-sprintf/) | slop | Two calls for what `fmt.Errorf` does in one, and the `%v` flattens the cause into text, so callers can no longer test it with `errors.Is(err, fs.ErrNotExist)`. | Use `fmt.Errorf` with `%w` to wrap the cause. | CS063 |
| [String built with += in a loop](go/string-concat-in-loop/) | efficiency | Go strings are immutable: each `+=` allocates a new string and copies everything built so far, O(n²) for n cells. | Write to a `strings.Builder` and call `String()` once. | CS010 |
| [slices.Contains inside a loop](go/slices-contains-in-loop/) | efficiency | `slices.Contains(banned, u)` scans the whole slice for every user: O(users × banned). | Build a `map[string]struct{}` once and test membership in O(1) on average. | CS008 |

## Measured

Efficiency entries are backed by measurements, not only by the complexity argument. Python entries were run with `codeslop bench <entry>/slop.py -F <function> -a <entry>/clean.py` on generated inputs; times are medians on one machine, so read the ratio, not the absolute numbers.

| Entry | Tool | Function, input, n | Slop | Clean | Speed-up | Notes |
|---|---|---|---|---|---|---|
| [Deduplicate with 'not in list'](python/dedupe-membership/) | codeslop bench | `unique`, list[int], 10,000 | 122 ms | 283 µs | 430× | n^1.86 vs n^1.13 |
| [Build a string with += in a loop](python/string-building/) | codeslop bench | `to_csv_line`, list[int], 10,000 | 695 µs | 397 µs | 1.75× | n^1.01 vs n^1.0: CPython resizes the string in place when nothing else refers to it, so += stays linear here; other interpreters (PyPy) and strings with other references do not get this |
| [Sort the same list on every iteration](python/sort-in-loop/) | codeslop bench | `above_median`, list[int], 3,000 | 728 ms | 310 µs | 2,345× | n^2.47 vs n^1.34 |
| [Sort only to take the first or last element](python/sorted-for-min-max/) | codeslop bench | `spread`, list[int], 10,000 | 2.06 ms | 153 µs | 13.5× | n^1.4 vs n^1.03 |
| [Use a list as a FIFO queue with pop(0)](python/pop-front-queue/) | codeslop bench | `drain`, list[int], 10,000 | 5.69 ms | 181 µs | 31× | n^1.6 vs n^1.07 |
| [Count frequencies with list.count in a loop](python/count-in-loop/) | codeslop bench | `frequencies`, list[int], 10,000 | 532 ms | 368 µs | 1,443× | n^2.01 vs n^1.07 |
| [Nested loops to find a pair](python/pair-search/) | codeslop bench | `has_pair_with_sum`, list[int], 3,000 | 134 ms | 164 µs | 817× | n^2.09 vs n^1.07 |
| [Spread the accumulator inside reduce](javascript/reduce-spread/) | Node.js 22 harness | `indexById`, array of {id, name}, 10,000 | 11.9 s | 1.41 ms | 8,448× | 51× at n=100, 239× at n=1,000 |
| [strlen in the loop condition](c/strlen-in-loop-condition/) | C harness, GCC 13 -O2 (Clang 18 alike) | `to_upper`, char string, 100,000 | 71.4 ms | 0.063 ms | 1,100× | count_vowels, which only reads the string, is hoisted by both compilers at -O2 (0.05 ms) but takes 73 ms at -O0 |
| [Containers passed and iterated by value](cpp/pass-by-value-copies/) | C++ harness, GCC 13 -O2 | `total_length`, 1,000 strings of 40 chars, 1,000 calls, 1,000 | 54.7 ms | 0.29 ms | 190× | every call copies the vector and each string twice (parameter and loop variable) |
| [std::endl in a loop](cpp/endl-in-loop/) | C++ harness, GCC 13 -O2 | `print_all`, ints, std::cout redirected to a file, 100,000 | 27.3 ms | 3.35 ms | 8× | one write(2) per line against one per buffer; same output |
