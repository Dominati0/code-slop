# Strengths: what the code already does right

Next to its findings, a report lists **strengths**: good practices the engine can
verify from the file itself. The CLI marks them with a green `✓` in
`--show-code` / `--explain` and lists them under "Done right" in the plain
report; the JSON report has them in `strengths`.

Strengths are **never part of the quality score**. The score only measures what
is wrong (see [scoring.md](scoring.md)), so a strength cannot hide or offset a
finding, and adding strength checks never changes anyone's score.

Every check is conservative: it reports a strength only when the evidence is in
the file. When it is not (a buffer that arrives as a pointer parameter, a size
that comes from a macro defined in another header), nothing is claimed either
way. The file is read without the preprocessor, so only `#define NAME <number>`
macros in the same file are evaluated.

## C and C++

| id | name | reported when |
|----|------|---------------|
| GP001 | bounded-scanf | Every `%s` / `%[` conversion of `scanf`, `fscanf` or `sscanf` has a width. When the destination is an array declared in the file, the width must also be at most its size − 1 (room for `\0`): `char s[50]; scanf("%49s", s)`. A width larger than the array, or any conversion without a width, gives no strength. |
| GP002 | sized-buffer-call | `fgets` / `snprintf` / `vsnprintf` write into an array declared in the file, with `sizeof buf` (any spelling) or a constant no larger than its declared size. Pointers give nothing: `sizeof p` would be the pointer's size. |
| GP003 | checked-result | The return value of a `scanf`-family call is compared or tested; or the result of `malloc`, `calloc`, `realloc`, `aligned_alloc`, `strdup`, `strndup`, `fopen`, `fdopen` or `tmpfile` is tested for NULL (`!p`, `p == NULL`, `if (p)`, …) before any other use of the variable. `p = realloc(p, n)` never counts: on failure the old block is lost even when `p` is checked. |
| GP004 | const-pointer-parameter | A pointer parameter points to `const` (`const int *values`) or a C++ parameter is a const reference (`const std::string& s`). `int *const p` (a const pointer to mutable data) does not count. |
| GP005 | bounded-index-loop | A `for (i = 0; i < B; i++)` loop that does not change `i` in its body indexes an array `a[i]` declared in the file, and `B` is the array's declared size (same text, a value no larger, or `sizeof a / sizeof a[0]`). If any indexed array is smaller than `B`, no strength is reported. |
| GP006 | released-resource | Memory from `malloc` / `calloc` / `realloc` / `strdup` / `strndup`, or a file from `fopen` / `tmpfile`, stored in a variable, is released later in the same function with `free(p)` / `fclose(f)`. The good side of CS047. |
| GP007 | initialized-accumulator | A local scalar or array of a primitive type with an initialiser (`int sum = 0;`, `int cnt[26] = {0};`) whose first use is an accumulation inside a loop (`sum += x`, `cnt[c]++`). The good side of CS045. |
| GP008 | pointer-reset-after-free | `free(p);` directly followed by `p = NULL;` (any spelling of null): a later use crashes clearly instead of reading freed memory. The good side of CS055. |

Python, JavaScript and TypeScript have no strength checks yet.

The weak sides are rules, and they do cost points: unbounded `scanf("%s")` and
`gets` are CS028; a `scanf` width, `fgets` or `snprintf` size larger than the
buffer (or `sizeof` of a pointer) is CS029; an allocation or `fopen` result used
before a NULL test, and `p = realloc(p, n)`, are CS030. A resource never released is CS047, a counter read
before it has a value is CS045, and a pointer used after `free` is CS055. A call is never both a
strength and a finding.
