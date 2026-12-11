"""Rules CS018–CS028: each fires on its pattern and stays quiet on the look-alikes it must not report."""

import textwrap

import pytest
from codeslop_engine import AnalysisReport, analyze
from codeslop_engine.rules import rule_languages


def code(source: str, filename: str) -> AnalysisReport:
    report = analyze(textwrap.dedent(source), filename=filename)
    assert report.parsed, report.syntax_error
    return report


def only(report: AnalysisReport, rule_id: str):
    return [f for f in report.findings if f.rule_id == rule_id]


def test_rule_coverage():
    every = {"python", "javascript", "typescript", "c", "cpp", "java", "go"}
    for rule_id in ("CS019", "CS020", "CS021"):
        assert set(rule_languages(rule_id)) == every
    assert set(rule_languages("CS018")) == every - {"go"}
    for rule_id in ("CS022", "CS024", "CS026", "CS027", "CS028"):
        assert set(rule_languages(rule_id)) == {"c", "cpp"}
    assert set(rule_languages("CS023")) == every
    assert rule_languages("CS025") == ["c"]


# CS018 single-iteration-loop -------------------------------------------------------------------------------

@pytest.mark.parametrize(("source", "filename"), [
    ("void f(void) { int i; for (i = 0; i < 1; i++) { g(); } }", "a.c"),
    ("void f(void) { for (int i = 5; i > 4; --i) g(); }", "a.c"),
    ("void f(void) { int n = 0; while (n < 1) { g(); n++; } }", "a.c"),
    ("function f() { for (let i = 0; i < 1; i++) { g(); } }", "a.js"),
    ("function f() { let c = 0; while (c < 1) { g(); c += 1; } }", "a.js"),
    ("def f():\n    for _ in range(1):\n        g()\n", "a.py"),
    ("def f(x):\n    for v in [x]:\n        g(v)\n", "a.py"),
    ("def f():\n    i = 0\n    while i < 1:\n        g()\n        i += 1\n", "a.py"),
])
def test_single_iteration_loop_is_reported(source, filename):
    (finding,) = only(code(source + "\n", filename), "CS018")
    assert "runs exactly once" in finding.message


def test_zero_iteration_loop_says_it_never_runs():
    (finding,) = only(code("void f(void) { for (int i = 0; i < 0; i++) g(); }\n", "a.c"), "CS018")
    assert "never runs" in finding.message


@pytest.mark.parametrize(("source", "filename"), [
    ("void f(void) { for (int i = 0; i < 2; i++) g(); }", "a.c"),
    ("void f(int n) { for (int i = 0; i < n; i++) g(); }", "a.c"),
    ("void f(void) { for (int i = 0; i < 1; i++) { i = g(); } }", "a.c"),                # index changed in body
    ("void f(void) { int n = 0; while (n < 1) { g(&n); n++; } }", "a.c"),               # changed through `&`
    ("void f(void) { int n = 0; h(); while (n < 1) { n += g(); n++; } }", "a.c"),       # another write
    ("void f(void) { do { if (g()) break; h(); } while (0); }", "a.c"),                 # the macro idiom
    ("void f(void) { for (double x = 0.0; x < 1.0; x++) g(); }", "a.c"),               # not integers
    ("function f() { let c = 0; const inc = () => c++; while (c < 1) { inc(); c++; } }", "a.js"),
    ("def f(xs):\n    for x in range(len(xs)):\n        g(x)\n", "a.py"),
    ("def f():\n    global i\n    i = 0\n    while i < 1:\n        g()\n        i += 1\n", "a.py"),
])
def test_loops_that_may_repeat_are_not_reported(source, filename):
    assert not only(code(source + "\n", filename), "CS018")


# CS019 self-comparison -------------------------------------------------------------------------------------

@pytest.mark.parametrize(("source", "filename", "fix"), [
    ("int f(double x) { return x == x; }", "a.c", "!isnan(x)"),
    ("bool f(double x) { return x != x; }", "a.cpp", "std::isnan(x)"),
    ("function f(x) { return x !== x; }", "a.js", "Number.isNaN(x)"),
    ("def f(x):\n    return x != x\n", "a.py", "math.isnan(x)"),
])
def test_self_comparison_suggests_the_nan_function(source, filename, fix):
    (finding,) = only(code(source + "\n", filename), "CS019")
    assert f"`{fix}`" in finding.suggestion


def test_strict_self_comparison_is_always_false():
    (finding,) = only(code("int f(int x) { return x < x; }\n", "a.c"), "CS019")
    assert "always false" in finding.message


@pytest.mark.parametrize(("source", "filename"), [
    ("int f(void) { return g() == g(); }", "a.c"),            # two calls may differ
    ("int f(int *p) { return *p++ == *p++; }", "a.c"),
    ("int f(void) { return 1 == 1; }", "a.c"),
    ("function f() { return next() === next(); }", "a.js"),
    ("def f():\n    return g() == g()\n", "a.py"),
])
def test_comparisons_that_may_differ_are_not_reported(source, filename):
    assert not only(code(source + "\n", filename), "CS019")


# CS020 collapsible-if --------------------------------------------------------------------------------------

@pytest.mark.parametrize(("source", "filename"), [
    ("void f(int a, int b) { if (a) { if (b) { g(); } } }", "a.c"),
    ("void f(int a, int b) { if (a) if (b) g(); }", "a.c"),
    ("function f(a, b) { if (a) { if (b) { g(); } } }", "a.js"),
    ("def f(a, b):\n    if a:\n        if b:\n            g()\n", "a.py"),
])
def test_collapsible_if_is_reported(source, filename):
    (finding,) = only(code(source + "\n", filename), "CS020")
    assert "guard the same block" in finding.message


def test_a_chain_of_nested_ifs_is_one_finding():
    (finding,) = only(code("void f(int a, int b, int c) { if (a) { if (b) { if (c) g(); } } }\n", "a.c"), "CS020")
    assert "3 nested" in finding.message and "(a) && (b) && (c)" in finding.suggestion


@pytest.mark.parametrize(("source", "filename"), [
    ("void f(int a, int b) { if (a) { if (b) g(); } else h(); }", "a.c"),
    ("void f(int a, int b) { if (a) { if (b) g(); else h(); } }", "a.c"),
    ("void f(int a, int b) { if (a) { h(); if (b) g(); } }", "a.c"),
    ("void f(int a) { if (a) { if constexpr (N > 1) g(); } }", "a.cpp"),
    ("void f(int a) { if (a) { if (int b = g(); b > 0) h(b); } }", "a.cpp"),
    ("def f(a, b):\n    if a:\n        if b:\n            g()\n    else:\n        h()\n", "a.py"),
])
def test_ifs_with_more_to_them_are_not_reported(source, filename):
    assert not only(code(source + "\n", filename), "CS020")


# CS021 banner-comments -------------------------------------------------------------------------------------

BANNERED_C = "\n".join(f"/* ========== PART {i} ========== */\nvoid f{i}(void) {{ g(); }}\n" for i in range(4))


def test_a_banner_above_every_function_is_reported_once():
    (finding,) = only(code(BANNERED_C, "a.c"), "CS021")
    assert finding.location.line == 1 and "4 decorative banner comments" in finding.message


def test_python_banners_are_reported():
    source = "\n".join(f"# ---------- part {i} ----------\ndef f{i}():\n    pass\n" for i in range(3))
    assert only(code(source, "a.py"), "CS021")


@pytest.mark.parametrize("source", [
    # Two banners are a page layout, not a habit.
    "/* ========== A ========== */\nvoid f(void) {}\n/* ========== B ========== */\nvoid g(void) {}\n",
    # Banners that group several functions are section headings.
    "\n".join(f"/* ========== PART {i} ========== */\nvoid f{i}(void) {{}}\nvoid g{i}(void) {{}}\n"
              for i in range(4)),
    # Plain comments above functions are documentation.
    "\n".join(f"/* Does part {i}. */\nvoid f{i}(void) {{}}\n" for i in range(4)),
])
def test_section_headings_and_doc_comments_are_not_reported(source):
    assert not only(code(source, "a.c"), "CS021")


# CS022 redundant-assignment --------------------------------------------------------------------------------

LADDER = """\
int valid(double x) {
    int ok = 0;
    if (x > 0) {
        if (x < 10) {
            ok = 1;
        } else {
            ok = 0;
        }
    } else {
        ok = 0;
    }
    return ok;
}
"""


def test_assigning_the_value_a_variable_already_holds_is_reported():
    (finding,) = only(code(LADDER, "a.c"), "CS022")
    assert "line(s) 7, 10" in finding.message


@pytest.mark.parametrize("source", [
    "int f(int x) { int ok = 0; if (x) ok = 1; else ok = 0; return ok; }",   # the else undoes nothing...
    "int f(int n) { int t = 0; for (int i = 0; i < n; i++) { t = 0; t += i; } return t; }",  # reset per pass
    "int f(int x) { int ok = 0; g(&ok); ok = 0; return ok; }",                # changed through a pointer
    "int f(void) { int ok = 0; ok = g(); ok = 0; return ok; }",
    "int f(int x) { static int ok = 0; ok = 0; return ok; }",
])
def test_assignments_that_may_change_the_value_are_not_reported(source):
    report = code(source + "\n", "a.c")
    if "ok = 1; else ok = 0" in source:
        # ...but the else branch itself is still redundant: ok is 0 there.
        assert len(only(report, "CS022")) == 1
    else:
        assert not only(report, "CS022")


def test_cpp_reference_arguments_may_change_a_variable():
    assert not only(code("void g(int&);\nint f() { int a = 0; g(a); a = 0; return a; }\n", "a.cpp"), "CS022")


# CS023 redundant-temporary ---------------------------------------------------------------------------------

def test_copy_of_an_unchanged_variable_is_reported():
    (finding,) = only(code("double f(double a) { double copy = a; return copy * 2; }\n", "a.c"), "CS023")
    assert "`copy` is a copy of `a`" in finding.message


def test_assign_then_return_is_reported():
    (finding,) = only(code("int f(int a) { int r; r = a * 2; return r; }\n", "a.c"), "CS023")
    assert "`return a * 2;`" in finding.suggestion


@pytest.mark.parametrize("source", [
    "double f(int a) { double d = a; return d / 2; }",                      # a conversion
    "int f(int a) { int b = a; a++; return a + b; }",                       # a snapshot before a change
    "int f(int a) { int b = a; b++; return b; }",
    "int f(int a) { int b = a; g(&b); return b; }",
    "long f(int a) { int r; r = a; return r; }",                            # return type differs
    "int f(int a) { int r = a; if (a) return r; return 0; }",              # not on the next line... but a copy
])
def test_meaningful_temporaries_are_not_reported(source):
    findings = only(code(source + "\n", "a.c"), "CS023")
    if source.startswith("int f(int a) { int r = a; if"):
        assert [f.message for f in findings] == ["`r` is a copy of `a`, and neither changes afterwards."]
    else:
        assert not findings


# CS024 loop-without-effect ---------------------------------------------------------------------------------

DEAD_LOOP = """\
static int positive(int v) { return v > 0; }
int f(const int *xs, int n) {
    int last = 0;
    int i;
    for (i = 0; i < n; i++) {
        if (positive(xs[i])) {
            last = xs[i];
        }
    }
    for (i = 0; i < n; i++) {
        g(xs[i]);
    }
    return 0;
}
"""


def test_loop_whose_result_is_never_read_is_reported():
    (finding,) = only(code(DEAD_LOOP, "a.c"), "CS024")
    assert finding.location.line == 5 and "`last`" in finding.message


@pytest.mark.parametrize("source", [
    DEAD_LOOP.replace("return 0;", "return last;"),                   # the result is used
    DEAD_LOOP.replace("positive(xs[i])", "check(xs[i])"),             # a call that may have effects
    DEAD_LOOP.replace("last = xs[i];", "out[i] = xs[i];"),            # writes an array
    DEAD_LOOP.replace("g(xs[i]);", "g(xs[i], i);").replace("for (i = 0; i < n; i++) {\n        g",
                                                             "for (; i < n; i++) {\n        g"),  # reads `i`
    "int f(int n) { int i; for (i = 0; i < n; i++) { if (g(i)) break; } return i; }",
])
def test_loops_with_an_effect_are_not_reported(source):
    assert not only(code(source + "\n", "a.c"), "CS024")


# CS025 unused-include --------------------------------------------------------------------------------------

def test_unused_and_redundant_includes_are_reported():
    source = "#include <stdio.h>\n#include <stdlib.h>\n#include <math.h>\nint main(void) { printf(\"%p\", NULL); }\n"
    found = {f.location.line: f.message for f in only(code(source, "a.c"), "CS025")}
    assert set(found) == {2, 3}
    assert "<stdio.h>" in found[2] and "unused" in found[3]


@pytest.mark.parametrize(("source", "filename"), [
    ("#include <math.h>\ndouble f(double x) { return sqrt(x); }", "a.c"),
    ("#include <math.h>\n#define ROOT(x) sqrtf(x)\nfloat f(float x) { return ROOT(x); }", "a.c"),
    ("#include <stddef.h>\n#include <stdio.h>\nvoid f(void) { puts(NULL); }", "a.c"),     # where NULL belongs
    ("#include <math.h>\n#include \"local.h\"\nint f(void) { return 0; }", "a.c"),      # local.h may need it
    ("#include <math.h>\nint f(void);", "a.h"),
    ("#include <unknown_header.h>\nint f(void) { return 0; }", "a.c"),
    ("#include <math.h>\nint f(void) { return 0; }", "a.cpp"),
])
def test_includes_that_may_be_needed_are_not_reported(source, filename):
    assert not only(code(source + "\n", filename), "CS025")


# CS026 unused-definition -----------------------------------------------------------------------------------

def test_unused_macro_type_and_static_function_are_reported():
    source = ("#include <stdio.h>\n#define UNUSED 1\n#define USED 2\ntypedef struct { int a; } Lonely;\n"
              "static int helper(void) { return USED; }\nint main(void) { return 0; }\n")
    found = {f.location.line: f for f in only(code(source, "a.c"), "CS026")}
    assert set(found) == {2, 4, 5}
    assert found[5].confidence == 0.9


def test_unused_public_function_is_reported_only_next_to_main():
    public = "int helper(void) { return 1; }\n"
    assert not only(code(public, "a.c"), "CS026")
    (finding,) = only(code(public + "int main(void) { return 0; }\n", "a.c"), "CS026")
    assert finding.confidence == 0.6


@pytest.mark.parametrize(("source", "filename"), [
    ("#define _GNU_SOURCE\n#include <stdio.h>\nint main(void) { return 0; }", "a.c"),    # feature-test macro
    ("#define CONFIG 1\n#include <stdio.h>\nint main(void) { return 0; }", "a.c"),       # may configure stdio
    ("static void init(void) __attribute__((constructor));\nstatic void init(void) { g(); }", "a.c"),
    ("__attribute__((constructor)) static void init(void) { g(); }", "a.c"),
    ("#define UNUSED 1\ntypedef int Unused;\nstatic int helper(void) { return 0; }", "a.h"),
    ("typedef enum { RED, GREEN } Color;\nint f(void) { return RED; }", "a.c"),           # enumerator used
    ("static int helper(void);\nstatic int helper(void) { return 0; }\nint (*p)(void) = helper;", "a.c"),
])
def test_definitions_that_may_be_used_are_not_reported(source, filename):
    assert not only(code(source + "\n", filename), "CS026")


# CS027 intermediate-buffer, CS028 unbounded-string-write ----------------------------------------------------

FORMAT = """\
void format(double v, char *out) {
    char tmp[100];
    sprintf(tmp, "%.2f", v);
    strcpy(out, tmp);
}
"""


def test_format_then_copy_is_reported():
    (finding,) = only(code(FORMAT, "a.c"), "CS027")
    assert finding.location.line == 3 and "snprintf(out" in finding.suggestion
    assert {f.location.line for f in only(code(FORMAT, "a.c"), "CS028")} == {3, 4}


def test_buffers_used_for_more_are_not_reported():
    source = FORMAT.replace("strcpy(out, tmp);", "strcpy(out, tmp);\n    puts(tmp);")
    assert not only(code(source, "a.c"), "CS027")


@pytest.mark.parametrize(("source", "severity"), [
    ("void f(char *b) { gets(b); }", "high"),
    ("void f(char *d, const char *s) { strcat(d, s); }", "medium"),
    ("void f(char *b, int n) { std::sprintf(b, \"%d\", n); }", "medium"),
    ("void f(char *b) { scanf(\"%s\", b); }", "medium"),
    ("void f(FILE *in, char *b, int *n) { fscanf(in, \"%d %[^\\n]\", n, b); }", "medium"),
])
def test_unbounded_writes_are_reported(source, severity):
    (finding,) = only(code(source + "\n", "a.cpp"), "CS028")
    assert finding.severity.value == severity


@pytest.mark.parametrize("source", [
    "void f(char *b) { strcpy(b, \"literal\"); }",
    "void f(char *b, int n) { snprintf(b, 16, \"%d\", n); }",
    "void f(char *b, const char *s) { strncpy(b, s, 15); }",
    "void f(char *b) { scanf(\"%49s\", b); }",
    "void f(int *n) { scanf(\"%d%%%*s\", n); }",
])
def test_bounded_writes_are_not_reported(source):
    assert not only(code(source + "\n", "a.c"), "CS028")


# CS001 in C: struct values have no constructors ------------------------------------------------------------

def test_unused_struct_local_is_reported_in_c_only():
    source = "typedef struct { int a; } Config;\nConfig make(void);\nvoid f(void) { Config c; c = make(); }\n"
    assert only(code(source, "a.c"), "CS001")
    assert not only(code(source, "a.cpp"), "CS001")
