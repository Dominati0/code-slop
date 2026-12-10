"""JavaScript / TypeScript implementations of the shared rules: each fires on its pattern and stays quiet on
the idiomatic or deliberately excluded versions."""

import textwrap

import pytest
from codeslop_engine import AnalysisReport, EngineConfig, analyze


def js(source: str, filename: str = "snippet.js", **kwargs) -> AnalysisReport:
    report = analyze(textwrap.dedent(source), filename=filename, **kwargs)
    assert report.parsed, report.syntax_error
    return report


def ids(report: AnalysisReport) -> list[str]:
    return [f.rule_id for f in report.findings]


def only(report: AnalysisReport, rule_id: str):
    return [f for f in report.findings if f.rule_id == rule_id]


# CS001 unused-variable ------------------------------------------------------------------------------------

def test_unused_local_is_reported():
    (finding,) = only(js("function f(a) {\n  const unused = a * 2;\n  return a;\n}\n"), "CS001")
    assert "`unused`" in finding.message and finding.location.line == 2 and finding.symbol == "f"


def test_variables_read_in_closures_shorthand_and_jsx_are_used():
    source = """
    function f(a) {
      const x = 1, y = 2, Comp = a, z = 3;
      const g = () => x;
      return [g, { y }, <Comp />, `${z}`];
    }
    """
    assert "CS001" not in ids(js(source))


def test_write_only_variable_is_unused():
    source = "function f(items) {\n  let count = 0;\n  for (const i of items) {\n    count += 1;\n  }\n}\n"
    assert [f.message for f in only(js(source), "CS001")] == ["Local variable `count` is declared but its value "
                                                              "is never read."]


def test_destructuring_and_exclusions():
    report = js("""
    function f(o, arr) {
      const {a, ...rest} = o;      // a is named to exclude it from rest: not reported
      const [first, second] = arr;
      const _ignored = 1;
      return [rest, first];
    }
    """)
    assert [f.message.split("`")[1] for f in only(report, "CS001")] == ["second"]
    assert only(report, "CS001")[0].confidence == 0.75


def test_eval_disables_unused_variable():
    assert "CS001" not in ids(js("function f() {\n  const x = 1;\n  return eval('x');\n}\n"))


# CS002 unreachable-code -----------------------------------------------------------------------------------

def test_statement_after_return_is_unreachable():
    (finding,) = only(js("function f() {\n  return 1;\n  console.log('never');\n}\n"), "CS002")
    assert finding.location.line == 3 and "after `return` on line 2" in finding.message


def test_hoisted_and_type_only_declarations_after_return_are_not_dead_code():
    source = """
    function f(): number {
      return helper();
      function helper() { return 1; }
      var later;
      type T = number;
      interface I { x: T }
    }
    """
    assert "CS002" not in ids(js(source, filename="a.ts"))


def test_code_after_break_in_switch_case():
    source = "function f(x) {\n  switch (x) {\n    case 1:\n      break;\n      x++;\n  }\n}\n"
    assert [f.location.line for f in only(js(source), "CS002")] == [5]


# CS004 / CS005 / CS015 / CS016 structure ------------------------------------------------------------------

def test_nesting_counts_else_if_as_a_sibling():
    flat = "function f(a) {\n" + "".join(f"  {'} else ' if i else ''}if (a === {i}) {{\n    g();\n" for i in range(8)) \
        + "  }\n}\n"
    report = js(flat)
    assert report.metrics.functions[0].max_nesting_depth == 1
    assert "CS004" not in ids(report)


def test_deep_nesting_is_reported_at_the_deepest_block():
    source = """
    function f(a) {
      for (const x of a) {
        if (x) {
          while (x.next) {
            try {
              if (x.y) { g(); }
            } catch (e) { throw e; }
          }
        }
      }
    }
    """
    (finding,) = only(js(source), "CS004")
    assert "5 levels" in finding.message and finding.location.line == 7


def test_cyclomatic_complexity_counts_eslint_decision_points():
    source = """
    function f(a, b) {
      if (a && b) {}
      const c = a ? 1 : 2;
      for (;;) { break; }
      while (a) {}
      do {} while (b);
      for (const x of a) {}
      try {} catch (e) {}
      switch (a) { case 1: break; case 2: break; default: break; }
      a ??= b || c;
    }
    """
    # 1 + if + && + ternary + for + while + do + for-of + catch + 2 cases + ??= + ||
    assert js(source).metrics.functions[0].cyclomatic_complexity == 13


def test_high_complexity_reported_above_limit():
    body = "".join(f"  if (a === {i}) return {i};\n" for i in range(11))
    (finding,) = only(js(f"function f(a) {{\n{body}  return -1;\n}}\n"), "CS005")
    assert "complexity 12" in finding.message


def test_long_function_and_parameters_respect_config():
    source = "function f(a, b, c) {\n" + "  a++;\n" * 5 + "}\n"
    report = js(source, config=EngineConfig(long_function_lines=4, max_parameters=2))
    assert {"CS015", "CS016"} <= set(ids(report))


def test_typescript_this_parameter_is_not_counted():
    report = js("function f(this: Window, a: number, b?: string) { return a; }\n", filename="a.ts")
    assert report.metrics.functions[0].parameters == 2


# CS007 single-method-class --------------------------------------------------------------------------------

def test_class_with_constructor_and_one_method():
    source = "class Greeter {\n  constructor(n) { this.n = n; }\n  greet() { return this.n; }\n}\n"
    (finding,) = only(js(source), "CS007")
    assert "`greet()`" in finding.message


@pytest.mark.parametrize("source", [
    "class A extends B {\n  constructor() { super(); }\n  run() {}\n}\n",
    "class A {\n  x = 1;\n  constructor() {}\n  run() {}\n}\n",
    "class A {\n  constructor() {}\n  static run() {}\n}\n",
    "class A {\n  constructor() {}\n  get run() { return 1; }\n}\n",
])
def test_richer_classes_are_not_single_method(source):
    assert "CS007" not in ids(js(source))


# CS008 list-membership-in-loop ----------------------------------------------------------------------------

def test_array_includes_in_loop_and_in_iteration_callback():
    source = """
    const BLOCKED = ["a", "b"];
    function f(items) {
      const out = [];
      for (const x of items) { if (!BLOCKED.includes(x)) out.push(x); }
      return items.filter((x) => BLOCKED.indexOf(x) < 0);
    }
    """
    assert [f.location.line for f in only(js(source), "CS008")] == [5, 6]


def test_includes_outside_loops_on_sets_and_on_rebuilt_arrays_is_fine():
    source = """
    const allowed = ["a"];
    const allowedSet = new Set(allowed);
    function f(items, name) {
      const ok = allowed.includes(name);
      for (const x of items) {
        const local = [x, x + 1];
        if (local.includes(name) || allowedSet.has(x) || name.includes(x)) return ok;
      }
    }
    """
    assert "CS008" not in ids(js(source))


def test_array_reassigned_to_non_array_is_not_assumed_an_array():
    source = "let xs = [];\nxs = new Set();\nfor (const x of ys) { xs.includes(x); }\n"
    assert "CS008" not in ids(js(source))


# CS009 index-only loop ------------------------------------------------------------------------------------

def test_counted_loop_used_only_for_element_reads():
    source = "function sum(xs) {\n  let s = 0;\n  for (let i = 0; i < xs.length; i++) {\n    s += xs[i];\n  }\n" \
             "  return s;\n}\n"
    (finding,) = only(js(source), "CS009")
    assert "for (const item of xs)" in finding.suggestion


@pytest.mark.parametrize("body", ["xs[i] = 0;", "use(xs[i], i);", "use(xs[i + 1]);", "i += 2;"])
def test_counted_loop_that_needs_the_index(body):
    source = f"function f(xs) {{\n  for (let i = 0; i < xs.length; i++) {{\n    {body}\n  }}\n}}\n"
    assert "CS009" not in ids(js(source))


# CS011 trivial-wrapper ------------------------------------------------------------------------------------

def test_forwarding_function_and_arrow():
    report = js("function getUser(id) {\n  return fetchUser(id);\n}\nconst load = (a, b) => read(a, b);\n")
    assert [f.symbol for f in only(report, "CS011")] == ["getUser", "load"]


@pytest.mark.parametrize("source", [
    "function f(a) {\n  return g(a, 1);\n}\n",
    "function f(a, b) {\n  return g(b, a);\n}\n",
    "async function f(a) {\n  return g(a);\n}\n",
    "const o = { f: (a) => g(a) };\n",
    "class C {\n  m(a) { return g(a); }\n}\n",
    "function f(...a) {\n  return g(...a);\n}\n",
])
def test_not_trivial_wrappers(source):
    assert "CS011" not in ids(js(source))


def test_method_reference_wrapper_has_lower_confidence_and_mentions_bind():
    (finding,) = only(js("function log(msg) {\n  return console.log(msg);\n}\n"), "CS011")
    assert finding.confidence == 0.6 and ".bind(console)" in finding.suggestion


# CS012 redundant-boolean ----------------------------------------------------------------------------------

def test_if_else_returning_booleans_and_boolean_ternary():
    source = """
    function a(x) {
      if (x > 1) {
        return true;
      } else {
        return false;
      }
    }
    const b = (x) => x ? false : true;
    """
    findings = only(js(source), "CS012")
    assert "return Boolean(x > 1)" in findings[0].suggestion
    assert "!(x)" in findings[1].suggestion


def test_strict_comparison_with_true_is_not_flagged():
    assert "CS012" not in ids(js("const f = (x) => x === true;\n"))


# CS017 silenced-exception ---------------------------------------------------------------------------------

def test_empty_catch_and_empty_promise_catch():
    source = "try { a(); } catch (e) {}\np.catch(() => {});\ntry { b(); } catch {\n  // best effort\n}\n"
    findings = only(js(source), "CS017")
    assert [f.location.line for f in findings] == [1, 2, 3]
    assert [f.confidence for f in findings] == [0.8, 0.8, 0.5]


def test_catch_that_handles_the_error_is_fine():
    assert "CS017" not in ids(js("try { a(); } catch (e) { report(e); }\n"))


# Rules deliberately not ported ----------------------------------------------------------------------------

def test_python_only_rules_never_fire_on_js():
    source = """
    function f(items, opts = {}) {
      let s = "";
      for (const x of items) { s += x; }
      try { g(); } catch (e) { throw e; }
      return [s, opts];
    }
    """
    assert not {"CS003", "CS006", "CS010", "CS013", "CS014"} & set(ids(js(source)))
