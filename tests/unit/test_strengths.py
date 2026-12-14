"""Strengths: good practices verified from the file, reported separately and never scored."""

import textwrap

import pytest
from codeslop_engine import analyze
from codeslop_engine.strengths import all_checks

pytest.importorskip("tree_sitter_c")


def strengths(source: str, language: str = "c"):
    report = analyze(textwrap.dedent(source), filename=f"snippet.{'c' if language == 'c' else 'cpp'}")
    return [(s.check_id, s.location.line) for s in report.strengths], report


def ids(source: str, language: str = "c") -> list[str]:
    return [check_id for check_id, _ in strengths(source, language)[0]]


def test_scanf_width_that_fits_the_buffer_is_a_strength():
    found, report = strengths("""
        #include <stdio.h>
        int main(void) {
            char name[50];
            scanf("%49s", name);
            return 0;
        }
    """)
    assert found == [("GP001", 5)]
    assert "`name[50]`" in report.strengths[0].message and "49" in report.strengths[0].message
    assert report.strengths[0].symbol == "main"


@pytest.mark.parametrize("call", [
    'scanf("%s", name);',  # no width
    'scanf("%50s", name);',  # no room for '\\0'
    'scanf("%10s %s", name, other);',  # one unbounded conversion spoils the call
    'scanf(fmt, name);',  # format not visible
])
def test_unbounded_or_overflowing_scanf_is_not_a_strength(call):
    assert "GP001" not in ids(f"""
        #include <stdio.h>
        void f(const char *fmt) {{
            char name[50];
            char other[8];
            {call}
        }}
    """)


def test_scanf_widths_follow_argument_positions_and_defines():
    found, report = strengths("""
        #include <stdio.h>
        #define LEN 16
        void f(FILE *in) {
            int age;
            char first[LEN], last[32];
            fscanf(in, "%d %*s %15s %31[^\\n]", &age, first, last);
        }
    """)
    assert ("GP001", 7) in found
    message = next(s.message for s in report.strengths if s.check_id == "GP001")
    assert "`first[LEN]`" in message and "`last[32]`" in message


def test_scanf_into_a_pointer_only_claims_the_width():
    found, report = strengths("""
        #include <stdio.h>
        void read(char *buf) { scanf("%19s", buf); }
    """)
    assert [c for c, _ in found] == ["GP001"]
    assert "width + 1" in report.strengths[0].message


def test_fgets_and_snprintf_sized_to_the_array():
    found, _ = strengths("""
        #include <stdio.h>
        #define SIZE 64
        void f(char *p) {
            char line[128];
            char out[SIZE];
            fgets(line, sizeof line, stdin);
            fgets(line, sizeof(line), stdin);
            fgets(line, 100, stdin);
            snprintf(out, SIZE, "%d", 1);
            fgets(line, 200, stdin);
            fgets(p, sizeof p, stdin);
        }
    """)
    assert found == [("GP002", 7), ("GP002", 8), ("GP002", 9), ("GP002", 10)]


def test_checked_allocation_and_fopen():
    found, _ = strengths("""
        #include <stdio.h>
        #include <stdlib.h>
        int f(void) {
            int *a = malloc(10 * sizeof *a);
            if (a == NULL) return 1;
            FILE *fp = fopen("x", "r");
            if (!fp) { free(a); return 1; }
            char *b;
            if ((b = malloc(4)) == NULL) return 1;
            char *c = malloc(4);
            c[0] = 1;
            a = realloc(a, 20);
            if (!a) return 1;
            return 0;
        }
    """)
    assert [line for check_id, line in found if check_id == "GP003"] == [5, 7, 10]


def test_checked_scanf_result():
    found, _ = strengths("""
        #include <stdio.h>
        int f(void) {
            int n;
            if (scanf("%d", &n) != 1) return 1;
            while (scanf("%d", &n) == 1) {}
            scanf("%d", &n);
            return n;
        }
    """)
    assert [line for check_id, line in found if check_id == "GP003"] == [5, 6]


def test_const_pointer_and_const_reference_parameters():
    assert ids("int sum(const int *v, int n) { return v[0] + n; }") == ["GP004"]
    assert "GP004" not in ids("int sum(int *const v, int n) { return v[0] + n; }")
    assert "GP004" not in ids("int twice(const int n) { return 2 * n; }")
    found, report = strengths("#include <string>\nint len(const std::string& s) { return s.size(); }\n", "cpp")
    assert found == [("GP004", 2)] and "const reference" in report.strengths[0].message


def test_loop_bounded_by_the_array_size():
    found, _ = strengths("""
        #define N 10
        void f(void) {
            int a[N];
            int b[5];
            for (int i = 0; i < N; i++) a[i] = 0;
            for (int i = 0; i < sizeof a / sizeof a[0]; i++) a[i] = 0;
            for (int i = 0; i < 5; ++i) b[i] = 0;
            for (int i = 0; i < 10; i++) b[i] = 0;
            for (int i = 0; i < N; i++) { a[i] = b[i]; }
            for (int i = 0; i < N; i++) { a[i] = 0; i++; }
        }
    """)
    assert found == [("GP005", 6), ("GP005", 7), ("GP005", 8)]


def test_strengths_never_change_the_score():
    source = textwrap.dedent("""
        #include <stdio.h>
        int main(void) {
            char name[50];
            if (scanf("%49s", name) != 1) return 1;
            return 0;
        }
    """)
    report = analyze(source, filename="a.c")
    assert report.strengths
    without = analyze(source.replace('"%49s"', "fmt").replace("int main(void)", "int main(const char *fmt)"),
                      filename="a.c")
    assert report.score.overall == pytest.approx(without.score.overall, abs=0.5)
    assert "strengths" in report.to_dict() and all(
        "GP" not in d.source for dim in report.score.dimensions for d in dim.deductions)


def test_other_languages_and_check_registry():
    assert analyze("def f(x):\n    return x\n", filename="a.py").strengths == []
    specs = all_checks()
    assert [s.check_id for s in specs] == ["GP001", "GP002", "GP003", "GP004", "GP005", "GP006", "GP007", "GP008"]
    assert all(s.description and s.languages == ("c", "cpp") for s in specs)


def test_loop_below_the_size_says_it_fits():
    _, report = strengths("void f(void) { int e[10]; for (int i = 0; i < 9; i++) e[i] = 0; }")
    assert "which fits `e[10]`" in report.strengths[0].message
