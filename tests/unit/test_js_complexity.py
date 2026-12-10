"""Big-O estimation for JavaScript / TypeScript: estimates where the evidence supports one, unknown otherwise."""

import textwrap

import pytest
from codeslop_engine import analyze
from codeslop_engine.models import ValueKind


def estimates(source: str, filename: str = "a.js") -> dict[str, tuple[str, str]]:
    report = analyze(textwrap.dedent(source), filename=filename)
    assert report.parsed, report.syntax_error
    label = lambda e: e.notation if e.kind is ValueKind.ESTIMATED else "unknown"  # noqa: E731
    return {f.qualified_name: (label(f.time_complexity), label(f.space_complexity)) for f in report.metrics.functions}


def reasons(source: str, name: str, filename: str = "a.js") -> list[str]:
    report = analyze(textwrap.dedent(source), filename=filename)
    fn = next(f for f in report.metrics.functions if f.qualified_name == name)
    return fn.time_complexity.reasons


@pytest.mark.parametrize(("body", "time"), [
    ("return a + 1;", "O(1)"),
    ("let s = 0; for (const x of xs) { s += x; } return s;", "O(n)"),
    ("let s = 0; for (let i = 0; i < xs.length; i++) { s += xs[i]; } return s;", "O(n)"),
    ("for (let i = xs.length - 1; i >= 0; i--) { use(i); }", "unknown"),  # `use` is not visible
    ("let c = 0; for (let i = xs.length - 1; i >= 0; i -= 1) { c++; } return c;", "O(n)"),
    ("let c = 0; for (let i = 0; i < 10; i++) { c++; } return c;", "O(1)"),
    ("let c = 0; for (let i = 1; i < n; i *= 2) { c++; } return c;", "O(log n)"),
    ("let c = 0; for (const a of xs) { for (const b of ys) { c++; } } return c;", "O(n^2)"),
    ("let c = 0; for (const k in obj) { c++; } return c;", "O(n)"),
    ("return xs.map((x) => x * 2);", "O(n)"),
    ("return xs.filter((x) => x > 0).map((x) => x * 2);", "O(n)"),
    ("return xs.slice().sort((a, b) => a - b);", "unknown"),  # `xs` could be a string
    ("return [...xs].sort((a, b) => a - b);", "O(n log n)"),
    ("const seen = new Set(xs); return ys.filter((y) => seen.has(y));", "O(n)"),
    ("const seen = []; return ys.filter((y) => seen.includes(y));", "O(n^2)"),
    ("return xs.reduce((acc, x) => acc + x, 0);", "O(n)"),
    ("return Object.keys(obj).length;", "O(n)"),
    ("return Math.max(a, b);", "O(1)"),
    ("return Math.max(...xs);", "O(n)"),
    ("while (a) { a--; } return a;", "unknown"),
    ("do { a--; } while (a);", "unknown"),
    ("return fetch(a);", "unknown"),
    ("return xs.includes(a);", "unknown"),  # array or string: cannot tell
    ("return 'abc'.includes(a);", "O(1)"),
    ("const q = [...xs]; while (q.length) q.shift();", "unknown"),
])
def test_time_estimates(body, time):
    assert estimates(f"function f(a, xs, ys, obj, n) {{ {body} }}\n")["f"][0] == time


def test_inner_loop_over_outer_element_is_unknown():
    source = """
    function f(rows) {
      let c = 0;
      for (const row of rows) {
        for (const cell of row.cells) c++;
      }
      return c;
    }
    function g(rows) {
      return rows.map((row) => row.cells.map((c) => c * 2));
    }
    function h(lines) {
      for (let i = 0; i < lines.length; i++) {
        const end = lines[i].length;
        for (let j = 0; j < end; j++) use(j);
      }
    }
    """
    result = estimates(source)
    assert result["f"][0] == result["g"][0] == result["h"][0] == "unknown"
    assert "outer loop variable `row`" in reasons(source, "f")[0]


def test_counted_loop_whose_index_changes_in_the_body_is_unknown():
    assert estimates("function f(xs) { for (let i = 0; i < xs.length; i++) { i += 2; } }\n")["f"][0] == "unknown"


def test_typescript_annotations_tell_arrays_from_strings():
    source = """
    export function a(xs: number[], x: number): boolean { return xs.includes(x); }
    export function b(s: string, x: string): boolean { return s.includes(x); }
    export function c(xs: Array<string>, ys: string[]): string[] { return ys.filter((y) => xs.includes(y)); }
    export function d(xs: ReadonlySet<string>, ys: string[]): string[] { return ys.filter((y) => xs.has(y)); }
    """
    result = estimates(source, "a.ts")
    assert result["a"][0] == "O(n)" and result["b"][0] == "O(1)"
    assert result["c"][0] == "O(n^2)" and result["d"][0] == "O(n)"


def test_same_file_calls_methods_and_constructors_are_resolved():
    source = """
    function total(xs) { let s = 0; for (const x of xs) s += x; return s; }
    function totals(groups) { let s = 0; for (const g of groups) s += total(groups); return s; }
    const square = (x) => x * x;
    function squares(xs) { return xs.map(square); }
    class Stack {
      constructor() { this.items = []; }
      push(x) { this.items.push(x); }
      pushAll(xs) { for (const x of xs) this.push(x); }
    }
    function build(xs) { const s = new Stack(); s.pushAll(xs); return s; }
    """
    result = estimates(source)
    assert result["totals"][0] == "O(n^2)"
    assert result["squares"][0] == "O(n)"
    assert result["Stack.pushAll"][0] == "O(n)"
    assert result["build"][0] == "unknown"  # `s.pushAll` is a method call on a local object, not `this`
    assert "calls `total`, estimated at O(n)." in reasons(source, "totals")


def test_recursion_is_unknown():
    source = "function fib(n) { return n < 2 ? n : fib(n - 1) + fib(n - 2); }\n"
    assert estimates(source)["fib"] == ("unknown", "unknown")
    assert "recursive" in reasons(source, "fib")[0]


def test_callback_reference_with_non_constant_cost_is_unknown():
    source = """
    function sum(xs) { let s = 0; for (const x of xs) s += x; return s; }
    function sums(groups) { return groups.map(sum); }
    """
    assert estimates(source)["sums"][0] == "unknown"


@pytest.mark.parametrize(("body", "space"), [
    ("let s = 0; for (const x of xs) s += x; return s;", "O(1)"),
    ("const out = []; for (const x of xs) out.push(x * 2); return out;", "O(n)"),
    ("return xs.map((x) => x * 2);", "O(n)"),
    ("const m = {}; for (const x of xs) { m[x] = true; } return m;", "O(n)"),
    ("const out = []; for (const a of xs) { for (const b of ys) out.push([a, b]); } return out;", "O(n^2)"),
    ("return new Set(xs);", "O(n)"),
    ("return [...xs, ...ys];", "O(n)"),
])
def test_space_estimates(body, space):
    assert estimates(f"function f(xs, ys) {{ {body} }}\n")["f"][1] == space


def test_reasons_name_the_evidence():
    source = "function f(xs, ys) {\n  const seen = [];\n  return ys.filter((y) => seen.includes(y));\n}\n"
    found = reasons(source, "f")
    assert found[0].startswith("n is the size of the largest input")
    assert any("`.filter()` visits every element of `ys`" in r for r in found)
    assert any("`seen.includes(y)` scans an array (O(n))" in r for r in found)


def test_sloppy_fixture_estimates_match_its_findings():
    from pathlib import Path

    path = Path(__file__).parent.parent / "fixtures" / "javascript" / "sloppy.js"
    result = estimates(path.read_text())
    assert result["filterMessages"] == ("O(n^2)", "O(n)")  # the CS008 lookup inside the loop
    assert result["total"] == ("O(n)", "O(1)")
    assert result["getUser"] == ("unknown", "unknown")  # calls a function it cannot see
