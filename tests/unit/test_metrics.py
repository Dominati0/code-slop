import ast

from codeslop_engine.astutil import cyclomatic_complexity, max_nesting_depth
from codeslop_engine.metrics import count_lines, maintainability_index

from tests.conftest import run


def cc(source: str) -> int:
    return cyclomatic_complexity(ast.parse(source).body[0])


def test_cyclomatic_complexity_counts_decisions():
    assert cc("def f():\n    return 1\n") == 1
    assert cc("def f(x):\n    if x:\n        return 1\n    return 2\n") == 2
    assert cc("def f(a, b, c):\n    if a and b or c:\n        return 1\n") == 4
    assert cc("def f(xs):\n    return [x for x in xs if x if x > 1]\n") == 4
    assert cc("def f(x):\n    try:\n        pass\n    except A:\n        pass\n    except B:\n        pass\n") == 3


def test_nested_function_complexity_is_not_counted_in_parent():
    assert cc("def f():\n    def g(x):\n        if x:\n            return 1\n    return g\n") == 1


def test_nesting_depth():
    tree = ast.parse("for a in b:\n    if a:\n        while a:\n            pass\n")
    assert max_nesting_depth(tree.body) == 3


def test_count_lines():
    source = "# comment\n\nx = 1  # trailing\n\"\"\"doc\nstring\"\"\"\n"
    assert count_lines(source) == (5, 3, 1, 1)


def test_maintainability_index_bounds():
    assert maintainability_index(0, 1, 0) == 100.0
    assert 0 <= maintainability_index(10_000, 50, 2_000) <= 100


def test_file_metrics():
    report = run("""
        class A:
            def m(self):
                return 1

        def f(x):
            if x:
                return 1
            return 2
    """)
    m = report.metrics
    assert m.function_count == 2 and m.class_count == 1
    assert m.max_cyclomatic_complexity == 2
    assert {fn.qualified_name for fn in m.functions} == {"A.m", "f"}
    assert all(0 <= fn.maintainability_index <= 100 for fn in m.functions)
