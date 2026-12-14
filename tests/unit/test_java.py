"""Java: parsing, metrics, complexity estimates and rules (each rule fires on its pattern and stays quiet on
the look-alikes it must not report)."""

import textwrap

import pytest
from codeslop_engine import AnalysisReport, analyze
from codeslop_engine.parser import SUPPORTED_LANGUAGES, detect_language
from codeslop_engine.rules import rule_languages


def java(source: str, filename: str = "App.java") -> AnalysisReport:
    report = analyze(textwrap.dedent(source), filename=filename)
    assert report.parsed, report.syntax_error
    return report


def rules(report: AnalysisReport) -> list[str]:
    return [f.rule_id for f in report.findings]


def in_class(body: str) -> str:
    return "class A {\n" + textwrap.indent(textwrap.dedent(body), "    ") + "}\n"


def test_detected_and_supported():
    assert detect_language("src/Main.java") == "java"
    assert "java" in SUPPORTED_LANGUAGES


def test_syntax_error_is_reported_not_analysed():
    report = analyze("class A { void f( { }", filename="A.java")
    assert not report.parsed and report.syntax_error.line == 1


def test_metrics():
    report = java(in_class("""
        // a comment
        int f(int a, int b) {
            if (a > 0 && b > 0) {
                for (int i = 0; i < a; i++) {
                    b++;
                }
            }
            return a > b ? a : b;
        }
        A() {}
        Runnable r = () -> { System.out.println("x"); };
    """))
    m = report.metrics
    assert m.comment_lines == 1 and m.class_count == 1
    funcs = {f.qualified_name: f for f in m.functions}
    assert set(funcs) == {"A.f", "A.A", "A.r"}
    f = funcs["A.f"]
    assert (f.cyclomatic_complexity, f.max_nesting_depth, f.parameters) == (5, 2, 2)


@pytest.mark.parametrize(("body", "time", "space"), [
    ("int f(int[] xs) { int s = 0; for (int x : xs) s += x; return s; }", "O(n)", "O(1)"),
    ("boolean f(List<Integer> xs) { for (int i = 0; i < xs.size(); i++) for (int j = i + 1; j < xs.size(); j++) "
     "if (xs.get(i).equals(xs.get(j))) return true; return false; }", "O(n^2)", "O(1)"),
    ("List<String> f(List<String> xs) { List<String> out = new ArrayList<>(); for (String x : xs) out.add(x); "
     "Collections.sort(out); return out; }", "O(n log n)", "O(n)"),
    ("int f(int n) { int s = 0; for (int i = 1; i < n; i *= 2) s++; return s; }", "O(log n)", "O(1)"),
    ("int[] f(int n) { return new int[n]; }", "O(1)", "O(n)"),
    ("boolean f(Set<String> seen, List<String> xs) { for (String x : xs) if (seen.contains(x)) return true; "
     "return false; }", "O(n)", "O(1)"),
    ("boolean f(List<String> seen, List<String> xs) { for (String x : xs) if (seen.contains(x)) return true; "
     "return false; }", "O(n^2)", "O(1)"),
])
def test_complexity(body, time, space):
    report = java("import java.util.*;\n" + in_class(body))
    f = report.metrics.functions[0]
    assert (f.time_complexity.notation, f.space_complexity.notation) == (time, space), f.time_complexity.reasons


@pytest.mark.parametrize(("body", "reason"), [
    ("int f(int n) { return n <= 1 ? 1 : n * f(n - 1); }", "recursive"),
    ("int f(Iterator<String> it) { int c = 0; while (it.hasNext()) { it.next(); c++; } return c; }", "`while"),
    ("void f(Thing t) { t.run(); }", "not known"),
])
def test_complexity_unknown(body, reason):
    f = java("import java.util.*;\n" + in_class(body)).metrics.functions[0]
    assert f.time_complexity.notation is None and reason in f.time_complexity.reasons[0]


def test_constant_bound_is_constant():
    f = java(in_class("static final int N = 8;\nint f() { int s = 0; for (int i = 0; i < N; i++) s += i; return s; }"))
    assert f.metrics.functions[0].time_complexity.notation == "O(1)"


def test_rule_languages():
    for rule_id in ("CS001", "CS004", "CS005", "CS008", "CS009", "CS010", "CS012", "CS015", "CS016", "CS017",
                    "CS018", "CS019", "CS020", "CS021", "CS023", "CS031", "CS032"):
        assert "java" in rule_languages(rule_id), rule_id
    for rule_id in ("CS002", "CS003", "CS006", "CS007", "CS011", "CS013", "CS014"):
        assert "java" not in rule_languages(rule_id), rule_id
    assert rule_languages("CS060") == rule_languages("CS061") == ["java"]


@pytest.mark.parametrize(("body", "rule"), [
    ("void f() { int count = 0; int used = 1; g(used); }", "CS001"),
    ("String f(List<String> xs) { String s = \"\"; for (String x : xs) { s += x; } return s; }", "CS010"),
    ("String f(List<String> xs) { String s = \"\"; for (String x : xs) { s = s + x; } return s; }", "CS010"),
    ("int f(int[] xs) { int t = 0; for (int i = 0; i < xs.length; i++) { t += xs[i]; } return t; }", "CS009"),
    ("int f(List<Integer> xs) { int t = 0; for (int i = 0; i < xs.size(); i++) t += xs.get(i); return t; }", "CS009"),
    ("int f(List<String> a, List<String> b) { int n = 0; for (String x : a) if (b.contains(x)) n++; return n; }",
     "CS008"),
    ("boolean f(int x) { if (x > 0) { return true; } else { return false; } }", "CS012"),
    ("boolean f(int x) { return x > 0 ? true : false; }", "CS012"),
    ("boolean f(boolean b) { return b == true; }", "CS012"),
    ("void f() { try { g(); } catch (Exception e) { } }", "CS017"),
    ("void f() throws Exception { try { g(); } catch (Exception e) { throw e; } }", "CS032"),
    ("String f(String s) { String r = s.trim(); return r; }", "CS023"),
    ("boolean f(String s) { return s == \"yes\"; }", "CS060"),
    ("boolean f(String s) { return \"no\" != s; }", "CS060"),
    ("void f() { try { g(); } catch (Exception e) { e.printStackTrace(); } }", "CS061"),
    ("void f() { for (int i = 0; i < 1; i++) { g(); } }", "CS018"),
    ("boolean f(double x) { return x != x; }", "CS019"),
    ("void f(int a, int b) { if (a > 0) { if (b > 0) { g(); } } }", "CS020"),
])
def test_rule_fires(body, rule):
    assert rule in rules(java("import java.util.*;\n" + in_class(body)))


@pytest.mark.parametrize(("body", "rule"), [
    ("void f() { int ignored = g(); }", "CS001"),
    ("void f() { @SuppressWarnings(\"unused\") int x = g(); }", "CS001"),
    ("void f() { int x = 0; Runnable r = () -> System.out.println(x); r.run(); }", "CS001"),
    ("String f(List<String> xs) { for (String x : xs) { String s = \"\"; s += x; g(s); } return \"\"; }", "CS010"),
    ("String f(String s) { s += \"!\"; return s; }", "CS010"),
    ("int f(int[] xs) { int t = 0; for (int i = 0; i < xs.length; i++) { xs[i] = 0; t += i; } return t; }", "CS009"),
    ("int f(Set<String> a, List<String> b) { int n = 0; for (String x : b) if (a.contains(x)) n++; return n; }",
     "CS008"),
    ("int f(List<String> b, String k) { return b.contains(k) ? 1 : 0; }", "CS008"),
    ("boolean f(int x) { if (x > 0) { return true; } return g(); }", "CS012"),
    ("void f() { try { g(); } catch (Exception ignored) { } }", "CS017"),
    ("void f() { try { g(); } catch (Exception e) { log(e); } }", "CS017"),
    ("void f() throws Exception { try { g(); } catch (IOException e) { throw e; } catch (Exception e) { h(); } }",
     "CS032"),
    ("Object f(String s) { String r = s.trim(); return r; }", "CS023"),
    ("String f(String s) {\n  String r = s.trim()\n      .toLowerCase();\n  return r;\n}", "CS023"),
    ("boolean f(String s) { return s == null; }", "CS060"),
    ("boolean f(Object a, Object b) { return a == b; }", "CS060"),
    ("void f() { try { g(); } catch (Exception e) { e.printStackTrace(); throw new RuntimeException(e); } }",
     "CS061"),
    ("public static void main(String[] args) { try { g(); } catch (Exception e) { e.printStackTrace(); } }",
     "CS061"),
    ("void f() { for (int i = 0; i < 2; i++) { g(); } }", "CS018"),
    ("boolean f(int x, int y) { return x != y; }", "CS019"),
    ("void f(int a, int b) { if (a > 0) { if (b > 0) { g(); } } else { h(); } }", "CS020"),
])
def test_rule_quiet(body, rule):
    assert rule not in rules(java("import java.util.*;\n" + in_class(body)))


def test_print_stack_trace_skips_test_files():
    source = in_class("void f() { try { g(); } catch (Exception e) { e.printStackTrace(); } }")
    assert "CS061" in rules(java(source, "src/main/java/App.java"))
    assert "CS061" not in rules(java(source, "src/test/java/AppTest.java"))
    assert "CS061" not in rules(java(source, "AppTest.java"))


def test_placeholder_comment():
    report = java(in_class("double price() {\n  // In a real application, you would call the API.\n  return 1;\n}"),
                  "src/Shop.java")
    assert "CS031" in rules(report)
    assert "Java" not in report.findings[0].suggestion and "UnsupportedOperationException" in \
        report.findings[0].suggestion


def test_elided_code_and_placeholder_credential():
    found = rules(java("class A {\n  int count() {\n    // ... rest of the implementation ...\n    return 0;\n  }\n"
                       "  String key = \"your_api_key_here\";\n  /* ... other methods omitted for brevity ... */\n}"))
    assert found.count("CS064") == 2
    assert found.count("CS065") == 1
