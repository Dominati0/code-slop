"""CS044–CS057 and GP006–GP008: the mistakes and good habits of programming-lab C code."""

import textwrap

import pytest
from codeslop_engine import analyze
from codeslop_engine.fixes import fix_source

pytest.importorskip("tree_sitter_c")


def lines(source: str, rule_id: str, filename: str = "a.c") -> list[int]:
    report = analyze(textwrap.dedent(source), filename=filename)
    return [f.location.line for f in report.findings if f.rule_id == rule_id]


def messages(source: str, rule_id: str, filename: str = "a.c") -> list[str]:
    report = analyze(textwrap.dedent(source), filename=filename)
    return [f.message for f in report.findings if f.rule_id == rule_id]


def strengths(source: str, check_id: str) -> list[int]:
    report = analyze(textwrap.dedent(source), filename="a.c")
    return [s.location.line for s in report.strengths if s.check_id == check_id]


def fixed(source: str, filename: str = "a.c") -> str:
    return fix_source(textwrap.dedent(source), filename=filename).fixed


# ── CS044 array-index-out-of-bounds ──────────────────────────────────────────────────────────────────────────

BOUNDS = """
#define N 5
int g[3];
void f(int n, int p[10]) {
    int a[N];
    int m[3][4];
    for (int i = 0; i <= N; i++) a[i] = 0;
    for (int i = 1; i <= 5; i++) a[i] = 0;
    for (int i = 0; i < 3; i++) for (int j = 0; j <= 4; j++) m[i][j] = 0;
    for (int i = 0; i < N; i++) a[i + 1] = 0;
    for (int i = 0; i < N; i++) a[i - 1] = 0;
    for (int i = N; i >= 0; i--) a[i] = 0;
    a[5] = 1;
    m[3][0] = 1;
    g[3] = 1;
    for (int i = 0; i < N; i++) a[i] = 0;
    for (int i = 0; i <= N - 1; i++) a[i] = 0;
    for (int i = 0; i < n; i++) a[i] = 0;
    for (int i = 0; i <= 10; i++) p[i] = 0;
    for (int i = 0; i < N; i++) if (i > 0) a[i - 1] = a[i];
    for (int i = 0; i < N; i++) if (i + 1 < N) a[i + 1] = 0;
    for (int i = 0; i <= N; i++) { if (i == N) break; i += 0; a[i] = 0; }
    int *end = &a[5];
    int s = sizeof a[5];
}
"""


def test_cs044_reports_loops_and_constants_past_the_end():
    assert lines(BOUNDS, "CS044") == [7, 8, 9, 10, 11, 12, 13, 14, 15]


def test_cs044_explains_the_valid_range():
    found = messages(BOUNDS, "CS044")
    assert "`i` reaches 5, so `a[i]` uses index 5 of `a`, whose size is 5 (valid indices 0 to 4)." in found[0]
    assert any("dimension 2 has 4" in m for m in found)
    assert any("before the start of the array" in m for m in found)


def test_cs044_is_silent_on_lab_code_that_stays_in_bounds():
    source = """
        #include <stdio.h>
        int main(void) {
            int arr[100], n;
            scanf("%d", &n);
            for (int i = 0; i < n; i++) scanf("%d", &arr[i]);
            for (int i = 0; i < n - 1; i++)
                for (int j = 0; j < n - 1 - i; j++)
                    if (arr[j] > arr[j + 1]) { int t = arr[j]; arr[j] = arr[j + 1]; arr[j + 1] = t; }
            char key[4][10] = {"A", "B", "C", "D"};
            for (int i = 0; i < 4; i++) printf("%s\\n", key[i]);
            return 0;
        }
    """
    assert lines(source, "CS044") == []


# ── CS045 uninitialized-variable ─────────────────────────────────────────────────────────────────────────────

UNINIT = """
#include <stdio.h>
#include <string.h>
int square(int x) { return x * x; }
int main(void) {
    int sum;
    int cnt[26];
    int *p;
    char s[10];
    int n = strlen(s);
    int count;
    int total = 0;
    int ok[3] = {0};
    int prev;
    int r;
    int x;
    for (int i = 0; i < 3; i++) sum += i;
    cnt[2]++;
    *p = 1;
    count++;
    for (int i = 0; i < 3; i++) { if (i > 0) total += prev; prev = i; }
    r = square(x);
    total += ok[1];
    return sum + n + count + total + r;
}
"""


def test_cs045_reports_reads_before_any_store():
    assert lines(UNINIT, "CS045") == [10, 17, 18, 19, 20, 22]
    assert "garbage, not 0" in messages(UNINIT, "CS045")[0]


def test_cs045_stays_silent_when_a_value_may_have_been_stored():
    source = """
        #include <stdio.h>
        void fill(int *v);
        int main(void) {
            int a, b, c, d;
            int arr[5];
            int x;
            scanf("%d", &a);
            if (a) b = 1; else b = 2;
            fill(&c);
            fill(arr);
            for (int i = 0; i < 5; i++) arr[i] = i;
            d = arr[0] + b + c;
            x = sizeof x;
            x = 0;
            return a + d + x;
        }
    """
    assert lines(source, "CS045") == []


def test_cs045_trusts_macros_and_cpp_streams():
    macro = """
        #define get(n) ((n) = 3)
        int f(void) { int n; get(n); return n; }
    """
    assert lines(macro, "CS045") == []
    cpp = """
        #include <iostream>
        int main() { int x; std::cin >> x; std::cout << x; }
    """
    assert lines(cpp, "CS045", "a.cpp") == []


# ── CS046 format-argument-mismatch ───────────────────────────────────────────────────────────────────────────

FORMATS = """
#include <stdio.h>
int main(void) {
    int n, a[5];
    float f;
    double d;
    char name[20], c;
    scanf("%d", n);
    scanf("%d", a[0]);
    scanf("%f", &d);
    scanf("%lf", &f);
    scanf("%d", &d);
    scanf("%19s", &name);
    printf("%d\\n", &n);
    printf("%d\\n", d);
    printf("%f\\n", n);
    printf("%s\\n", c);
    scanf("%d %lf %19s %c", &n, &d, name, &c);
    printf("%d %.2f %s %c %*d\\n", n, d, name, c, 5, n);
    return 0;
}
"""


def test_cs046_reports_each_mismatch():
    assert lines(FORMATS, "CS046") == [8, 9, 10, 11, 12, 13, 14, 15, 16, 17]


def test_cs046_fixes_ampersands_and_double_conversions():
    out = fixed(FORMATS)
    assert 'scanf("%d", &n);' in out and 'scanf("%d", &a[0]);' in out
    assert 'scanf("%lf", &d);' in out and 'scanf("%f", &f);' in out
    assert 'scanf("%19s", name);' in out and 'printf("%d\\n", n);' in out
    assert 'printf("%d\\n", d);' in out  # which side is wrong is a guess: left to the reader


# ── CS047 resource-leak ──────────────────────────────────────────────────────────────────────────────────────

LEAKS = """
#include <stdio.h>
#include <stdlib.h>
int *keep(int n) { int *p = malloc(n * sizeof *p); return p; }
void store(int **out) { int *p = malloc(4); *out = p; }
int leak(int n) {
    int *p = malloc(n * sizeof *p);
    p[0] = 1;
    return p[0];
}
int fine(void) {
    FILE *f = fopen("a.txt", "r");
    if (f == NULL) return 1;
    fclose(f);
    char *s = malloc(5);
    free(s);
    return 0;
}
int main(void) {
    FILE *f = fopen("a.txt", "r");
    return f == NULL;
}
"""


def test_cs047_reports_unreleased_memory_and_files():
    assert lines(LEAKS, "CS047") == [7, 20]
    report = analyze(textwrap.dedent(LEAKS), filename="a.c")
    severities = {f.location.line: f.severity.value for f in report.findings if f.rule_id == "CS047"}
    assert severities == {7: "medium", 20: "low"}  # main's resources go back to the system at exit


def test_gp006_marks_released_resources():
    assert strengths(LEAKS, "GP006") == [12, 15]


# ── CS048 return-local-address ───────────────────────────────────────────────────────────────────────────────

def test_cs048_reports_pointers_to_locals():
    source = """
        char *a(void) { char buf[10] = "x"; return buf; }
        int *b(void) { int x = 1; return &x; }
        int *c(void) { int v[3] = {0}; return &v[1]; }
        char *d(void) { static char buf[10]; return buf; }
        int *e(int *p) { return p; }
        char *f(char s[]) { return s; }
        int *g(void) { int *p = 0; return p; }
    """
    assert lines(source, "CS048") == [2, 3, 4]


# ── CS049 sizeof-array-parameter ─────────────────────────────────────────────────────────────────────────────

def test_cs049_reports_sizeof_of_decayed_arrays():
    source = """
        #include <stdio.h>
        int f(int a[]) { return sizeof(a) / sizeof(a[0]); }
        int g(int *p) { return sizeof p / sizeof *p; }
        int h(void) { int a[10]; return sizeof(a) / sizeof(a[0]); }
        int k(int *p) { return sizeof(p); }
        void m(char s[]) { fgets(s, sizeof s, stdin); }
    """
    assert lines(source, "CS049") == [3, 4]
    assert "CS029" in {f.rule_id for f in analyze(textwrap.dedent(source), filename="a.c").findings}


# ── CS050 string-compared-with-operator ──────────────────────────────────────────────────────────────────────

def test_cs050_reports_and_fixes_string_equality():
    source = """
        #include <stdio.h>
        int main(void) {
            char s[10], t[10];
            char *end = s;
            char grid[3][10];
            scanf("%9s %9s", s, t);
            if (s == "yes") puts("y");
            if (s != t) puts("n");
            if (grid[0] == "abc") puts("g");
            if (end == s) puts("same");
            if (s[0] == 'y') puts("c");
            return 0;
        }
    """
    assert lines(source, "CS050") == [8, 9, 10]
    out = fixed(source)
    assert 'if (strcmp(s, "yes") == 0)' in out and "if (strcmp(s, t) != 0)" in out
    assert "#include <string.h>" in out


def test_cs050_leaves_cpp_strings_alone():
    source = """
        #include <string>
        bool f(const std::string &s) { return s == "yes"; }
    """
    assert lines(source, "CS050", "a.cpp") == []


# ── CS051 assignment-in-condition ────────────────────────────────────────────────────────────────────────────

def test_cs051_reports_and_fixes_assignment_of_a_constant():
    source = """
        #include <stdio.h>
        int main(void) {
            int x = 0, c;
            if (x = 5) puts("five");
            while (x = 0) puts("never");
            while ((c = getchar()) != EOF) putchar(c);
            if ((x = c)) puts("set");
            return 0;
        }
    """
    assert lines(source, "CS051") == [5, 6]
    assert "always false" in messages(source, "CS051")[1]
    out = fixed(source)
    assert "if (x == 5)" in out and "while (x == 0)" in out and "if ((x = c))" in out


# ── CS052 integer-division ───────────────────────────────────────────────────────────────────────────────────

def test_cs052_reports_and_fixes_integer_quotients_stored_as_floating():
    source = """
        double avg(int s, int n) { return s / n; }
        int half(int s) { return s / 2; }
        int main(void) {
            int a[4] = {1, 2, 3, 4}, sum = 7, n = 2;
            double d = sum / n;
            float m = (a[1] + a[2]) / 2;
            double ok = sum / 2.0;
            double cast = (double)sum / n;
            d = 7 / 2;
            return (int)(d + m + ok + cast);
        }
    """
    assert lines(source, "CS052") == [2, 6, 7, 10]
    out = fixed(source)
    assert "return (double)s / n;" in out and "double d = (double)sum / n;" in out
    assert "float m = (double)(a[1] + a[2]) / 2;" in out


# ── CS053 empty-statement-body ───────────────────────────────────────────────────────────────────────────────

def test_cs053_reports_stray_semicolons():
    source = """
        #include <stdio.h>
        int main(void) {
            int i, n = 3;
            for (i = 0; i < n; i++);
            {
                printf("%d\\n", i);
            }
            if (n > 5);
                printf("big\\n");
            while (n-- > 0);
            for (i = 0; i < n; i++) {}
            return 0;
        }
    """
    assert lines(source, "CS053") == [5, 9]
    out = fixed(source)
    assert "for (i = 0; i < n; i++)\n" in out and "if (n > 5);" in out  # the `if` fix would be a guess


# ── CS054 switch-fallthrough ─────────────────────────────────────────────────────────────────────────────────

def test_cs054_reports_missing_breaks():
    source = """
        #include <stdio.h>
        #include <stdlib.h>
        void f(int m) {
            switch (m) {
            case 1:
                puts("one");
            case 2:
                puts("two");
                break;
            case 3:
            case 4:
                puts("three or four");
                /* fall through */
            case 5:
                puts("five");
                return;
            case 6:
                exit(1);
            case 7:
                if (m) { puts("x"); break; } else { puts("y"); break; }
            case 8:
                { puts("block"); break; }
            default:
                puts("other");
            }
        }
    """
    assert lines(source, "CS054") == [6]
    assert "`case 1:` has no `break`" in messages(source, "CS054")[0]


# ── CS055 use-after-free ─────────────────────────────────────────────────────────────────────────────────────

def test_cs055_reports_use_and_double_free():
    source = """
        #include <stdlib.h>
        struct node { int v; struct node *next; };
        void f(struct node *head, int *p, int *q, int *r) {
            while (head != NULL) {
                free(head);
                head = head->next;
            }
            free(p);
            p[0] = 1;
            free(q);
            free(q);
            free(r);
            r = NULL;
        }
    """
    assert lines(source, "CS055") == [7, 10, 12]
    assert "freed twice" in messages(source, "CS055")[2]


def test_gp008_marks_pointer_reset_after_free():
    source = """
        #include <stdlib.h>
        void f(int *p) { free(p); p = NULL; }
    """
    assert strengths(source, "GP008") == [3]


# ── CS056 void-main / CS057 fflush-stdin ─────────────────────────────────────────────────────────────────────

def test_cs056_and_cs057():
    source = """
        #include <stdio.h>
        void main() {
            int n;
            char c;
            scanf("%d", &n);
            fflush(stdin);
            scanf(" %c", &c);
            fflush(stdout);
        }
    """
    assert lines(source, "CS056") == [3]
    assert lines(source, "CS057") == [7]
    assert "int main()" in fixed(source)
    early = "void main() { int n = 1; if (n) return; }"
    assert lines(early, "CS056") == [1] and "void main()" in fixed(early)


# ── GP007 initialized-accumulator ────────────────────────────────────────────────────────────────────────────

def test_gp007_marks_counters_given_a_start_value():
    source = """
        int f(const char *s) {
            int sum = 0;
            int cnt[26] = {0};
            int last = 0;
            for (int i = 0; s[i]; i++) { sum += s[i]; cnt[s[i] - 'a']++; }
            last = sum;
            return last + cnt[0];
        }
    """
    assert strengths(source, "GP007") == [3, 4]


def test_gp007_names_the_loop_that_follows_the_start_value():
    source = """
        int f(const int *grid, int rows, int cols) {
            int count = 0;
            for (int r = 0; r < rows; r++) {
                for (int c = 0; c < cols; c++) {
                    if (grid[r * cols + c]) {
                        count++;
                    }
                }
            }
            return count;
        }
    """
    report = analyze(textwrap.dedent(source), filename="a.c")
    [strength] = [s for s in report.strengths if s.check_id == "GP007"]
    assert "the loop on line 4 adds to it" in strength.message
