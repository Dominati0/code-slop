"""Metrics for JavaScript / TypeScript use the Python definitions; Big-O is honestly unknown."""

import textwrap

from codeslop_engine import analyze
from codeslop_engine.models import ValueKind

SOURCE = textwrap.dedent("""\
    // header comment
    /* block
       comment */
    import { x } from "./x.js";

    export class Store {
      constructor(items) {
        this.items = items; // trailing comment
      }

      find(id) {
        return this.items.find((item) => item.id === id);
      }
    }

    export function render(store, ids) {
      const parts = ids.map(function (id) {
        const item = store.find(id);
        return item ? item.name : "?";
      });
      return `items:
    ${parts.join(",")}`;
    }
    """)


def test_line_counts():
    m = analyze(SOURCE, filename="a.js").metrics
    assert m.total_lines == 23
    assert m.blank_lines == 3
    assert m.comment_lines == 3  # the trailing comment shares a line with code
    assert m.code_lines == 17  # the template literal's second line counts as code


def test_functions_classes_and_names():
    m = analyze(SOURCE, filename="a.js").metrics
    assert m.class_count == 1
    names = [f.qualified_name for f in m.functions]
    # `item => ...` has an expression body: like a Python lambda it is part of `find`, not its own function.
    assert names == ["Store.constructor", "Store.find", "render", "render.<locals>.<anonymous@17>"]
    anonymous = m.functions[-1]
    assert anonymous.cyclomatic_complexity == 2 and anonymous.parameters == 1


def test_big_o_is_unknown_with_a_reason_and_noted_in_limitations():
    report = analyze(SOURCE, filename="a.js")
    for fn in report.metrics.functions:
        for est in (fn.time_complexity, fn.space_complexity):
            assert est.kind is ValueKind.UNKNOWN and est.notation is None
            assert "Python only" in est.reasons[0]
    assert any("Big-O" in line for line in report.score.limitations)
    assert any("rules are implemented for JavaScript/TypeScript" in line for line in report.score.limitations)


def test_python_limitations_unchanged():
    report = analyze("def f():\n    return 1\n", filename="a.py")
    assert not any("JavaScript" in line for line in report.score.limitations)


def test_maintainability_and_halstead_are_in_range():
    m = analyze(SOURCE, filename="a.js").metrics
    assert m.halstead_volume > 0
    assert 0 <= m.maintainability_index <= 100
    assert all(0 <= f.maintainability_index <= 100 for f in m.functions)


def test_typescript_types_do_not_add_complexity():
    source = ("export function f(a: string | number, b?: Array<string>): a is string {\n"
              "  return typeof a === 'string';\n}\n")
    fn = analyze(source, filename="a.ts").metrics.functions[0]
    assert fn.cyclomatic_complexity == 1 and fn.parameters == 2
