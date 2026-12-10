"""Complexity estimates must be conservative: unknown beats invented."""

from codeslop_engine.models import ValueKind

from tests.conftest import run


def estimate(source: str, name: str):
    report = run(source)
    fn = next(f for f in report.metrics.functions if f.name == name)
    return fn.time_complexity, fn.space_complexity


def test_constant():
    time, space = estimate("def f(a, b):\n    return a + b\n", "f")
    assert (time.kind, time.notation) == (ValueKind.ESTIMATED, "O(1)")
    assert space.notation == "O(1)"


def test_single_loop_is_linear():
    time, _ = estimate("def f(xs):\n    total = 0\n    for x in xs:\n        total += x\n    return total\n", "f")
    assert time.notation == "O(n)"
    assert any("loop over `xs`" in r for r in time.reasons)


def test_nested_independent_loops_are_quadratic():
    time, _ = estimate("""
        def pairs(xs, ys):
            out = []
            for x in xs:
                for y in ys:
                    out.append((x, y))
            return out
    """, "pairs")
    assert time.notation == "O(n^2)"


def test_list_membership_inside_loop_is_quadratic():
    time, _ = estimate("""
        def dedupe(xs):
            seen = []
            for x in xs:
                if x not in seen:
                    seen.append(x)
            return seen
    """, "dedupe")
    assert time.notation == "O(n^2)"


def test_set_membership_inside_loop_is_linear():
    time, space = estimate("""
        def dedupe(xs):
            seen = set()
            for x in xs:
                if x not in seen:
                    seen.add(x)
            return seen
    """, "dedupe")
    assert time.notation == "O(n)"
    assert space.notation == "O(n)"


def test_sorting_is_n_log_n():
    time, _ = estimate("def f(xs):\n    return sorted(xs)[0]\n", "f")
    assert time.notation == "O(n log n)"


def test_constant_range_loop_is_constant():
    time, _ = estimate("def f():\n    for i in range(10):\n        print(i)\n", "f")
    assert time.notation == "O(1)"


def test_same_file_calls_are_resolved():
    time, _ = estimate("""
        def inner(xs):
            return sum(xs)
        def outer(xs):
            for x in xs:
                inner(xs)
    """, "outer")
    assert time.notation == "O(n^2)"


def test_while_loop_is_unknown():
    time, _ = estimate("def f(n):\n    while n > 1:\n        n //= 2\n", "f")
    assert time.kind == ValueKind.UNKNOWN and time.notation is None
    assert "while" in time.reasons[0]


def test_recursion_is_unknown():
    time, _ = estimate("def fact(n):\n    return 1 if n < 2 else n * fact(n - 1)\n", "fact")
    assert time.kind == ValueKind.UNKNOWN


def test_unknown_callee_is_unknown():
    time, _ = estimate("def f(xs):\n    return mystery(xs)\n", "f")
    assert time.kind == ValueKind.UNKNOWN
    assert "mystery" in time.reasons[0]


def test_membership_on_unknown_type_is_unknown():
    time, _ = estimate("def f(xs, ys):\n    return [x for x in xs if x in ys]\n", "f")
    assert time.kind == ValueKind.UNKNOWN


def test_membership_with_annotation_is_known():
    time, _ = estimate("def f(xs: list[int], ys: set[int]):\n    return [x for x in xs if x in ys]\n", "f")
    assert time.notation == "O(n)"


def test_nested_structure_iteration_is_unknown():
    time, _ = estimate("def f(grid):\n    for row in grid:\n        for cell in row:\n            print(cell)\n", "f")
    assert time.kind == ValueKind.UNKNOWN
    assert "derived from the outer loop variable" in time.reasons[0]
