"""CS029 buffer-size-mismatch and CS030 unchecked-result: the weak side of strengths GP001–GP003."""

import textwrap

import pytest
from codeslop_engine import analyze

pytest.importorskip("tree_sitter_c")


def found(source: str, rule_id: str, filename: str = "a.c") -> list[int]:
    report = analyze(textwrap.dedent(source), filename=filename)
    return [f.location.line for f in report.findings if f.rule_id == rule_id]


def message(source: str, rule_id: str) -> str:
    report = analyze(textwrap.dedent(source), filename="a.c")
    return next(f.message for f in report.findings if f.rule_id == rule_id)


SIZES = """
#include <stdio.h>
#define LEN 16
void f(char *p, char q[]) {
    char name[50];
    char line[LEN];
    char big[256];
    scanf("%49s", name);
    scanf("%50s", name);
    scanf("%*s %99[^\\n]", name);
    fgets(line, sizeof line, stdin);
    fgets(line, 17, stdin);
    fgets(line, LEN, stdin);
    fgets(line, sizeof big, stdin);
    fgets(p, sizeof p, stdin);
    fgets(q, sizeof(q), stdin);
    snprintf(name, 64, "%d", 1);
    scanf("%49s", p);
}
"""


def test_cs029_reports_sizes_larger_than_the_buffer():
    assert found(SIZES, "CS029") == [9, 10, 12, 14, 15, 16, 17]
    assert "`name[50]`, which holds 50" in message(SIZES, "CS029")
    report = analyze(SIZES, filename="a.c")
    pointer = next(f for f in report.findings if f.rule_id == "CS029" and f.location.line == 15)
    assert "size of the pointer `p`" in pointer.message and pointer.severity.value == "medium"


def test_cs029_and_gp001_never_disagree():
    report = analyze(SIZES, filename="a.c")
    flagged = {f.location.line for f in report.findings if f.rule_id == "CS029"}
    good = {s.location.line for s in report.strengths}
    assert not flagged & good
    assert good == {8, 11, 13, 18}


UNCHECKED = """
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
struct node { int v; };
char *keep(size_t n) { char *s = malloc(n); return s; }
int f(const char *path) {
    int *a = malloc(10 * sizeof *a);
    a[0] = 1;
    struct node *n = malloc(sizeof *n);
    n->v = 2;
    FILE *fp = fopen(path, "r");
    fclose(fp);
    char *ok = malloc(4);
    if (!ok) return 1;
    ok[0] = 0;
    char *s = strdup(path);
    printf("%s", s);
    int *b;
    if ((b = malloc(4)) == NULL) return 1;
    b[0] = 0;
    b = realloc(b, 8);
    int *c = malloc(4);
    free(c);
    return 0;
}
"""


def test_cs030_reports_results_used_before_a_null_test():
    assert found(UNCHECKED, "CS030") == [8, 10, 12, 17, 22]
    report = analyze(UNCHECKED, filename="a.c")
    by_line = {f.location.line: f.message for f in report.findings if f.rule_id == "CS030"}
    assert "`a[0]`" in by_line[8] and "line 9" in by_line[8]
    assert "passed to `fclose`" in by_line[12] and "missing file" in by_line[12]
    assert "old block" in by_line[22]


def test_cs030_rules_are_registered_for_c_and_cpp_only():
    from codeslop_engine import rule_languages

    assert rule_languages("CS029") == rule_languages("CS030") == ["c", "cpp"]
    assert found("int *f(void) { int *p = (int *)malloc(4); p[0] = 1; return p; }\n", "CS030", "a.cpp") == [1]
