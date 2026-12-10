"""C / C++ implementations of the shared rules: each fires on its pattern and stays quiet on the idiomatic or
deliberately excluded versions."""

import textwrap

import pytest
from codeslop_engine import AnalysisReport, EngineConfig, analyze
from codeslop_engine.rules import rule_languages


def code(source: str, filename: str = "snippet.cpp", **kwargs) -> AnalysisReport:
    report = analyze(textwrap.dedent(source), filename=filename, **kwargs)
    assert report.parsed, report.syntax_error
    return report


def only(report: AnalysisReport, rule_id: str):
    return [f for f in report.findings if f.rule_id == rule_id]


def test_rule_coverage():
    for rule_id in ("CS001", "CS002", "CS004", "CS005", "CS012", "CS015", "CS016"):
        assert {"c", "cpp"} <= set(rule_languages(rule_id))
    for rule_id in ("CS008", "CS009", "CS017"):
        assert "cpp" in rule_languages(rule_id) and "c" not in rule_languages(rule_id)
    for rule_id in ("CS003", "CS006", "CS007", "CS010", "CS011", "CS013", "CS014"):
        assert not {"c", "cpp"} & set(rule_languages(rule_id))


# CS001 unused-variable ------------------------------------------------------------------------------------

def test_unused_local_is_reported():
    (finding,) = only(code("int f(int a) {\n  int unused = a * 2;\n  return a;\n}\n", "a.c"), "CS001")
    assert "`unused`" in finding.message and finding.location.line == 2 and finding.symbol == "f"


def test_write_only_local_is_reported():
    assert only(code("void f(int n) {\n  long count = 0;\n  for (int i = 0; i < n; i++) ++count;\n}\n"), "CS001")


@pytest.mark.parametrize("source", [
    "int f(int a) { int b = a; return b; }",
    "void f(void) { int x = 1; (void)x; }",                       # the idiomatic "unused on purpose"
    "void f(void) { int _ignored = 1; }",
    "void f(void) { [[maybe_unused]] int x = 1; }",
    "void f(void) { __attribute__((unused)) int x = 1; }",
    "void f(int* a) { int& r = a[0]; r = 1; }",                    # writes through a reference
    "void f(void) { std::lock_guard<std::mutex> lock(m); }",       # RAII objects are not primitive locals
    "void f(void) { int n = 3; std::vector<int> v(n); use(v); }",  # `v(n)` reads as a declaration
    "int f(void) { int x = 1; auto g = [x]() { return x; }; return g(); }",
    "void f(void) { int x; __asm__(\"\" : \"=r\"(x)); }",
])
def test_unused_local_exceptions(source):
    assert not only(code(source + "\n"), "CS001")


# CS002 unreachable-code -----------------------------------------------------------------------------------

def test_statement_after_return_is_unreachable():
    (finding,) = only(code("int f(int a) {\n  return a;\n  a++;\n}\n", "a.c"), "CS002")
    assert finding.location.line == 3 and "after `return` on line 2" in finding.message


def test_statement_after_break_in_case_is_unreachable():
    source = ("int f(int a) {\n  switch (a) {\n    case 1:\n      break;\n      a++;\n    default:\n      return 0;\n"
              "  }\n  return a;\n}\n")
    (finding,) = only(code(source, "a.c"), "CS002")
    assert finding.location.line == 5


@pytest.mark.parametrize("source", [
    "int f(int a) { if (a) goto out; return 1; out: return 0; }",        # a label is a jump target
    "int f(int a) { switch (a) { case 1: return 1; case 2: return 2; } return 0; }",
    "int f(int a) {\n  return a;\n#ifdef DEBUG\n  log_it();\n#endif\n}",  # the preprocessor decides
    "int f(int a) { return a; struct S { int x; }; }",
])
def test_unreachable_exceptions(source):
    assert not only(code(source + "\n", "a.c"), "CS002")


# Structure: CS004, CS005, CS015, CS016 --------------------------------------------------------------------

def test_structure_rules():
    nested = "void f(int a) {\n" + "".join("  " * i + "  if (a) {\n" for i in range(5)) + \
        "".join("  " * (4 - i) + "  }\n" for i in range(5)) + "}\n"
    (finding,) = only(code(nested, "a.c"), "CS004")
    assert "5 levels deep" in finding.message

    branches = "int f(int a) {\n" + "".join(f"  if (a == {i}) return {i};\n" for i in range(12)) + "  return 0;\n}\n"
    (finding,) = only(code(branches, "a.c"), "CS005")
    assert "complexity 13" in finding.message

    long_body = "void f(void) {\n" + "  g();\n" * 60 + "}\n"
    assert only(code(long_body, "a.c", config=EngineConfig(long_function_lines=50)), "CS015")

    params = "int f(int a, int b, int c, int d, int e, int g, int h) { return a; }\n"
    (finding,) = only(code(params, "a.c"), "CS016")
    assert "7 parameters" in finding.message and "struct" in finding.suggestion
    assert not only(code("int f(void) { return 0; }\n", "a.c"), "CS016")


def test_methods_and_lambdas_are_functions():
    report = code("""
        namespace app {
        class Box {
         public:
          int size() const { return n_; }
         private:
          int n_ = 0;
        };
        int Box2::get() { return 1; }
        }
        int main() { auto twice = [](int x) { return 2 * x; }; return twice(1); }
    """)
    names = [f.qualified_name for f in report.metrics.functions]
    assert names == ["app::Box::size", "app::Box2::get", "main", "main.<locals>.twice"]


# CS012 redundant-boolean ----------------------------------------------------------------------------------

def test_if_returning_booleans():
    source = "bool f(int a) {\n  if (a > 1) {\n    return true;\n  } else {\n    return false;\n  }\n}\n"
    (finding,) = only(code(source), "CS012")
    assert "`return a > 1;`" in finding.suggestion
    (negated,) = only(code("bool f(int a) { if (a) return false; else return true; }\n", "a.c"), "CS012")
    assert "`return !(a);`" in negated.suggestion


def test_conversion_suggestion_depends_on_the_language():
    (cpp,) = only(code("bool f(int a) { if (a) return true; else return false; }\n"), "CS012")
    assert "static_cast<bool>(a)" in cpp.suggestion
    (c,) = only(code("bool f(int a) { if (a) return true; else return false; }\n", "a.c"), "CS012")
    assert "(a) != 0" in c.suggestion


def test_ternary_booleans():
    (finding,) = only(code("bool f(int a) { return a == 2 ? true : false; }\n"), "CS012")
    assert "`a == 2`" in finding.suggestion


@pytest.mark.parametrize("source", [
    "bool f(int a) { return a == true; }",  # not redundant in C/C++: 2 == true is false
    "bool f(int a) { if (a) return true; return g(); }",
    "template <class T> bool f() { if constexpr (sizeof(T) > 4) { return true; } else { return false; } }",
])
def test_redundant_boolean_exceptions(source):
    assert not only(code(source + "\n"), "CS012")


# CS017 silenced-exception (C++) -------------------------------------------------------

def test_empty_catch():
    (finding,) = only(code("void f() {\n  try { g(); } catch (const std::exception& e) {}\n}\n"), "CS017")
    assert finding.confidence == 0.8
    (commented,) = only(code("void f() { try { g(); } catch (...) { /* best effort */ } }\n"), "CS017")
    assert commented.confidence == 0.5


# CS008 list-membership-in-loop (C++) ----------------------------------------------------------------------

def test_find_on_a_vector_inside_a_loop():
    source = """
        #include <vector>
        int f(const std::vector<int>& a, const std::vector<int>& b) {
            int hits = 0;
            for (int x : a) {
                if (std::find(b.begin(), b.end(), x) != b.end()) hits++;
            }
            return hits;
        }
    """
    (finding,) = only(code(source), "CS008")
    assert "`b`" in finding.message and "unordered_set" in finding.suggestion


@pytest.mark.parametrize("source", [
    "int f(const std::vector<int>& b, int x) { return std::find(b.begin(), b.end(), x) != b.end(); }",
    "int f(const std::set<int>& b, const std::vector<int>& a) { int h = 0; for (int x : a) "
    "h += std::count(b.begin(), b.end(), x); return h; }",
    "int f(const std::vector<int>& a) { int h = 0; for (int x : a) { std::vector<int> b = g(x); "
    "h += std::count(b.begin(), b.end(), x); } return h; }",
])
def test_find_exceptions(source):
    assert not only(code(source + "\n"), "CS008")


# CS009 index-only-loop (C++) ------------------------------------------------------------------------------

def test_index_only_loop():
    (finding,) = only(code("long f(const std::vector<int>& v) {\n  long s = 0;\n"
                           "  for (size_t i = 0; i < v.size(); ++i) {\n    s += v[i];\n  }\n  return s;\n}\n"),
                      "CS009")
    assert "`v[i]`" in finding.message and "for (const auto& item : v)" in finding.suggestion


@pytest.mark.parametrize("body", [
    "for (size_t i = 0; i < v.size(); ++i) v[i] = 0;",           # writes the element
    "for (size_t i = 0; i < v.size(); ++i) use(i, v[i]);",       # uses the index itself
    "for (size_t i = 0; i < v.size(); ++i) use(v[i + 1]);",
    "for (size_t i = 0; i < v.size(); ++i) use(&v[i]);",
    "for (size_t i = 1; i < v.size(); ++i) use(v[i]);",
])
def test_index_only_loop_exceptions(body):
    assert not only(code("void f(std::vector<int>& v) { " + body + " }\n"), "CS009")


def test_cpp_only_rules_do_not_run_on_c():
    report = code("void f(int *v, int n) { for (int i = 0; i < n; i++) use(v[i]); }\n", "a.c")
    assert not only(report, "CS009")


def test_findings_skip_unreadable_regions():
    source = "int f(int a) {\n  int unused GUARDED_BY(mu) = 0;\n  return a;\n  a++;\n}\n"
    report = code(source)
    assert not only(report, "CS001") and not only(report, "CS002")
