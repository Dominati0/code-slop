"""Benchmark sandbox tests. These start real subprocesses, so budgets are kept small."""

import pytest
from codeslop_bench import (
    BenchmarkSpec,
    BenchmarkSpecError,
    Limits,
    SandboxError,
    benchmark,
    check_function,
    compare_benchmarks,
    network_isolation_available,
)
from codeslop_bench.runner import SizeResult, observed_growth

SLOW = (
    "def dedupe(items):\n    seen = []\n    for x in items:\n        if x not in seen:\n"
    "            seen.append(x)\n    return seen\n"
)
FAST = (
    "def dedupe(items):\n    seen = set()\n    out = []\n    for x in items:\n        if x not in seen:\n"
    "            seen.add(x)\n            out.append(x)\n    return out\n"
)
QUICK = Limits(cpu_seconds=5, wall_seconds=10)


def spec(**kw):
    return BenchmarkSpec(**{"function": "f", "sizes": (10,), "budget_seconds_per_size": 0.05, **kw})


def run(source, **kw):
    result, _ = benchmark(source, spec(**kw), QUICK)
    return result


# --- spec validation (no subprocess) -------------------------------------------------------------


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"function": "1x"}, "identifier"),
        ({"input_kind": "graph"}, "input_kind"),
        ({"sizes": ()}, "between 1 and"),
        ({"sizes": (10, 5)}, "increasing"),
        ({"sizes": (10, 10)}, "increasing"),
        ({"sizes": (10**9,)}, "between 0 and"),
        ({"budget_seconds_per_size": 60}, "budget"),
    ],
)
def test_spec_validation(kwargs, message):
    with pytest.raises(BenchmarkSpecError, match=message):
        spec(**kwargs).validate()


@pytest.mark.parametrize(
    ("source", "ok"),
    [
        ("def f(x): pass", True),
        ("def f(x, y=1, *, z=2): pass", True),
        ("def f(*args): pass", True),
        ("def f(x, y): pass", False),
        ("def f(): pass", False),
        ("def f(x, *, key): pass", False),
        ("async def f(x): pass", False),
        ("class f: pass", False),
        ("def g(x): pass", False),
    ],
)
def test_check_function(source, ok):
    if ok:
        check_function(source, "f")
    else:
        with pytest.raises(BenchmarkSpecError):
            check_function(source, "f")


def test_growth_fit():
    rows = [SizeResult(n, n * n * 3.0, 0, 0, 1, 1, 0, "", {}) for n in (10, 100, 1000)]
    assert observed_growth(rows).exponent == 2.0
    assert observed_growth(rows[:2]).exponent is None


# --- measurement --------------------------------------------------------------------------------


def test_compare_measures_both_versions_on_the_same_inputs():
    bench = BenchmarkSpec("dedupe", sizes=(200, 600, 2000), budget_seconds_per_size=0.2)
    result = compare_benchmarks(SLOW, FAST, bench)
    assert result.all_outputs_match is True
    assert result.original.ok and result.proposed.ok
    assert [s.n for s in result.sizes] == [200, 600, 2000]
    assert result.sizes[-1].speedup > 3  # O(n^2) list scan vs O(n) set, at n=2000
    assert result.original.growth.exponent > result.proposed.growth.exponent + 0.5
    for row in result.original.results:
        assert row.median_ns > 0 and row.samples >= 1 and row.peak_memory_bytes > 0
        assert row.output == {"type": "list", "length": row.output["length"]}


def test_different_outputs_are_detected():
    wrong = "def dedupe(items):\n    return sorted(set(items))\n"
    result = compare_benchmarks(SLOW, wrong, BenchmarkSpec("dedupe", sizes=(50,), budget_seconds_per_size=0.05))
    assert result.all_outputs_match is False


def test_sets_compare_by_value():
    a = "def f(x):\n    return set(x)\n"
    b = "def f(x):\n    return {v for v in reversed(x)}\n"
    result = compare_benchmarks(a, b, spec(input_kind="list[str]", sizes=(100,)))
    assert result.all_outputs_match is True


@pytest.mark.parametrize("kind", ["list[int]", "sorted list[int]", "list[str]", "str", "int"])
def test_input_kinds(kind):
    assert run("def f(x):\n    return x\n", input_kind=kind).ok


def test_runtime_error_is_reported_with_line():
    result = run("def f(x):\n    return x[0] / 0\n")
    assert not result.ok
    assert result.error["error"] == "ZeroDivisionError" and result.error["line"] == 2 and result.error["n"] == 10


def test_prints_do_not_break_the_protocol():
    assert run("def f(x):\n    print('noise' * 100)\n    return len(x)\n").ok


# --- sandbox ------------------------------------------------------------------------------------
# Each snippet attempts something harmless that the sandbox must refuse before it happens.


@pytest.mark.parametrize(
    "source",
    [
        "import socket\ndef f(x): return 1",
        "def f(x): return __import__('socket').socket()",
        "import subprocess\ndef f(x): return 1",
        "import os\ndef f(x): return os.system('true')",
        "import os\ndef f(x): return os.listdir('.')",
        "import os\ndef f(x): return os.getpid() and os.fork()",
        "import ctypes\ndef f(x): return 1",
        "def f(x): return open('/etc/hostname').read()",
        "def f(x):\n    with open('out.txt', 'w') as fh:\n        fh.write('x')\n",
        "import shutil\ndef f(x): return shutil.copyfile('missing-a', 'missing-b')",
    ],
)
def test_dangerous_operations_are_blocked(source):
    result = run(source)
    assert not result.ok
    assert result.error["error"] == "Blocked"


def test_stdlib_imports_still_work():
    assert run("import bisect, heapq, collections\ndef f(x):\n    return heapq.nsmallest(3, x)\n").ok


def test_memory_limit():
    result, _ = benchmark("def f(x):\n    return [0] * (10**9)\n", spec(), Limits(memory_bytes=256 * 2**20))
    assert not result.ok and result.error["error"] == "MemoryError"


def test_cpu_limit():
    with pytest.raises(SandboxError, match="CPU time limit"):
        benchmark("def f(x):\n    while True:\n        pass\n", spec(), Limits(cpu_seconds=1, wall_seconds=10))


def test_wall_clock_limit():
    source = "import time\ndef f(x):\n    time.sleep(30)\n"
    with pytest.raises(SandboxError, match="time limit"):
        benchmark(source, spec(), Limits(cpu_seconds=20, wall_seconds=1))


def test_module_level_code_runs_inside_the_sandbox():
    result = run("import socket\nsocket.socket()\ndef f(x): return 1")
    assert not result.ok and result.error["stage"] == "load"


@pytest.mark.skipif(not network_isolation_available(), reason="no unprivileged network namespaces here")
def test_network_isolation_reported():
    _, isolated = benchmark("def f(x): return 1", spec(), QUICK)
    assert isolated is True
