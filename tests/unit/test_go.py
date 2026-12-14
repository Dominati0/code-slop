"""Go: parsing, metrics, complexity estimates and rules (each rule fires on its pattern and stays quiet on the
look-alikes it must not report)."""

import textwrap

import pytest
from codeslop_engine import AnalysisReport, analyze
from codeslop_engine.parser import SUPPORTED_LANGUAGES, detect_language
from codeslop_engine.rules import rule_languages

IMPORTS = 'package p\n\nimport (\n\t"errors"\n\t"fmt"\n\t"os"\n\t"slices"\n\t"sort"\n)\n\n' \
          'var _ = errors.New\nvar _ = fmt.Sprint\nvar _ = os.Open\n' \
          'var _ = slices.Contains[[]int]\nvar _ = sort.Ints\n\n'


def go(source: str, filename: str = "main.go") -> AnalysisReport:
    report = analyze(IMPORTS + textwrap.dedent(source), filename=filename)
    assert report.parsed, report.syntax_error
    return report


def rules(report: AnalysisReport) -> list[str]:
    return [f.rule_id for f in report.findings]


def test_detected_and_supported():
    assert detect_language("cmd/main.go") == "go"
    assert "go" in SUPPORTED_LANGUAGES


def test_syntax_error_is_reported_not_analysed():
    report = analyze("package p\nfunc f( {\n", filename="a.go")
    assert not report.parsed


def test_metrics():
    report = go("""
        // T is a point.
        type T struct{ x int }

        func (t *T) Get(a, b int) int {
        \tif a > 0 && b > 0 {
        \t\tfor i := 0; i < a; i++ {
        \t\t\tb++
        \t\t}
        \t}
        \tswitch a {
        \tcase 1:
        \t\treturn 1
        \tdefault:
        \t}
        \tf := func() int { return t.x }
        \treturn f()
        }
    """)
    m = report.metrics
    assert m.class_count == 1
    funcs = {f.qualified_name: f for f in m.functions}
    assert set(funcs) == {"T.Get", "T.Get.<locals>.f"}
    get = funcs["T.Get"]
    assert (get.cyclomatic_complexity, get.max_nesting_depth, get.parameters) == (5, 2, 2)


@pytest.mark.parametrize(("body", "time", "space"), [
    ("func f(xs []int) int {\n\ts := 0\n\tfor _, x := range xs {\n\t\ts += x\n\t}\n\treturn s\n}", "O(n)", "O(1)"),
    ("func f(xs []int) bool {\n\tfor i := 0; i < len(xs); i++ {\n\t\tfor j := i + 1; j < len(xs); j++ {\n"
     "\t\t\tif xs[i] == xs[j] {\n\t\t\t\treturn true\n\t\t\t}\n\t\t}\n\t}\n\treturn false\n}", "O(n^2)", "O(1)"),
    ("func f(xs []int) []int {\n\tvar out []int\n\tfor _, x := range xs {\n\t\tout = append(out, x)\n\t}\n"
     "\tsort.Ints(out)\n\treturn out\n}", "O(n log n)", "O(n)"),
    ("func f(n int) []int {\n\treturn make([]int, n)\n}", "O(n)", "O(n)"),
    ("func f(n int) int {\n\ts := 0\n\tfor i := 1; i < n; i *= 2 {\n\t\ts++\n\t}\n\treturn s\n}", "O(log n)", "O(1)"),
    ("const k = 8\n\nfunc f() int {\n\ts := 0\n\tfor i := 0; i < k; i++ {\n\t\ts += i\n\t}\n\treturn s\n}",
     "O(1)", "O(1)"),
    ("func f(xs, ys []int) int {\n\tn := 0\n\tfor _, x := range xs {\n\t\tif slices.Contains(ys, x) {\n"
     "\t\t\tn++\n\t\t}\n\t}\n\treturn n\n}", "O(n^2)", "O(1)"),
])
def test_complexity(body, time, space):
    f = go(body).metrics.functions[0]
    assert (f.time_complexity.notation, f.space_complexity.notation) == (time, space), f.time_complexity.reasons


@pytest.mark.parametrize(("body", "reason"), [
    ("func f(n int) int {\n\tif n < 2 {\n\t\treturn 1\n\t}\n\treturn n * f(n-1)\n}", "recursive"),
    ("func f(ch <-chan int) int {\n\tn := 0\n\tfor v := range ch {\n\t\tn += v\n\t}\n\treturn n\n}", "closed"),
    ("func f(n int) int {\n\tfor n > 1 {\n\t\tn /= 2\n\t}\n\treturn n\n}", "cannot be bounded"),
    ("func f(t T) {\n\tt.Run()\n}", "not visible"),
])
def test_complexity_unknown(body, reason):
    f = go(body).metrics.functions[0]
    assert f.time_complexity.notation is None and reason in f.time_complexity.reasons[0]


def test_rule_languages():
    for rule_id in ("CS002", "CS004", "CS005", "CS008", "CS009", "CS010", "CS012", "CS015", "CS016", "CS019",
                    "CS020", "CS021", "CS023", "CS031"):
        assert "go" in rule_languages(rule_id), rule_id
    for rule_id in ("CS001", "CS013", "CS017", "CS032", "CS040"):
        assert "go" not in rule_languages(rule_id), rule_id
    assert rule_languages("CS062") == rule_languages("CS063") == ["go"]


@pytest.mark.parametrize(("body", "rule"), [
    ("func f() int {\n\treturn 1\n\tfmt.Println(1)\n}", "CS002"),
    ("func f() {\n\tpanic(1)\n\tfmt.Println(1)\n}", "CS002"),
    ("func f(xs []string) string {\n\ts := \"\"\n\tfor _, x := range xs {\n\t\ts += x\n\t}\n\treturn s\n}", "CS010"),
    ("func f(xs []int) int {\n\tt := 0\n\tfor i := 0; i < len(xs); i++ {\n\t\tt += xs[i]\n\t}\n\treturn t\n}",
     "CS009"),
    ("func f(a, b []int) int {\n\tn := 0\n\tfor _, x := range a {\n\t\tif slices.Contains(b, x) {\n\t\t\tn++\n"
     "\t\t}\n\t}\n\treturn n\n}", "CS008"),
    ("func f(x int) bool {\n\tif x > 0 {\n\t\treturn true\n\t} else {\n\t\treturn false\n\t}\n}", "CS012"),
    ("func f(b bool) bool {\n\treturn b == false\n}", "CS012"),
    ("func f(s string) string {\n\tr := s + \"!\"\n\treturn r\n}", "CS023"),
    ("func f(x float64) bool {\n\treturn x != x\n}", "CS019"),
    ("func f(a, b int) {\n\tif a > 0 {\n\t\tif b > 0 {\n\t\t\tfmt.Println(a)\n\t\t}\n\t}\n}", "CS020"),
    ("func f(ps []string) {\n\tfor _, p := range ps {\n\t\tfh, _ := os.Open(p)\n\t\tdefer fh.Close()\n\t}\n}",
     "CS062"),
    ("func f(n int) error {\n\treturn errors.New(fmt.Sprintf(\"bad %d\", n))\n}", "CS063"),
])
def test_rule_fires(body, rule):
    assert rule in rules(go(body))


@pytest.mark.parametrize(("body", "rule"), [
    ("func f() int {\n\tgoto end\nend:\n\treturn 1\n}", "CS002"),
    ("func f(xs []string) {\n\tfor _, x := range xs {\n\t\ts := \"\"\n\t\ts += x\n\t\tfmt.Println(s)\n\t}\n}",
     "CS010"),
    ("func f(s string) int {\n\tt := 0\n\tfor i := 0; i < len(s); i++ {\n\t\tt += int(s[i])\n\t}\n\treturn t\n}",
     "CS009"),
    ("func f(xs []int) {\n\tfor i := 0; i < len(xs); i++ {\n\t\txs[i] = 0\n\t}\n}", "CS009"),
    ("func f(b []int, x int) bool {\n\treturn slices.Contains(b, x)\n}", "CS008"),
    ("func f(x int) bool {\n\tif ok := x > 0; ok {\n\t\treturn true\n\t} else {\n\t\treturn false\n\t}\n}", "CS012"),
    ("func f(s string) (out string) {\n\tr := s + \"!\"\n\treturn r\n}", "CS023"),
    ("func f(a, b int) {\n\tif a > 0 {\n\t\tif err := g(); err != nil {\n\t\t\tfmt.Println(a)\n\t\t}\n\t}\n}", "CS020"),
    ("func f(ps []string) {\n\tfor _, p := range ps {\n\t\tfunc() {\n\t\t\tfh, _ := os.Open(p)\n"
     "\t\t\tdefer fh.Close()\n\t\t}()\n\t}\n}", "CS062"),
    ("func f(ps []string) {\n\tfor _, p := range ps {\n\t\tfh, _ := os.Open(p)\n\t\tdefer fh.Close()\n"
     "\t\tbreak\n\t}\n}",
     "CS062"),
    ("func f(n int) error {\n\treturn fmt.Errorf(\"bad %d\", n)\n}", "CS063"),
])
def test_rule_quiet(body, rule):
    assert rule not in rules(go(body))


def test_generated_files_are_not_reported_unreachable():
    source = ("// Code generated by golex. DO NOT EDIT.\n\npackage p\n\n"
              "func f() int {\n\treturn 1\n\tgoto x\nx:\n\treturn 2\n}\n")
    assert "CS002" not in rules(analyze(source, filename="lex.go"))


def test_elided_code_and_placeholder_credential():
    found = rules(go("func f() int {\n\t// ... rest of the implementation ...\n\treturn 0\n}\n\n"
                     "var key = \"your_api_key_here\"\nvar raw = `sk-xxxx`"))
    assert found.count("CS064") == 1
    assert found.count("CS065") == 2


def test_placeholder_hint_in_struct_literal_is_quiet():
    source = ("type Field struct{ Placeholder string }\n\n"
              "var f = Field{Placeholder: \"your_api_key_here\"}")
    assert "CS065" not in rules(go(source))
