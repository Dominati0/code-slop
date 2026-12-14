"""C/C++ program benchmarks: build once, run on stdin of growing size, compare two versions."""

import shutil

import pytest
from codeslop_bench import BenchmarkSpecError, ProgramSpec, benchmark_program, make_stdin

pytestmark = pytest.mark.skipif(not shutil.which("cc") and not shutil.which("gcc"), reason="no C compiler")

COUNT_DISTINCT_SLOW = r"""
#include <stdio.h>
int a[100000];
int main(void) {
    int n;
    if (scanf("%d", &n) != 1) return 1;
    for (int i = 0; i < n; i++) scanf("%d", &a[i]);
    int distinct = 0;
    for (int i = 0; i < n; i++) {
        int dup = 0;
        for (int j = 0; j < i; j++) if (a[j] == a[i]) { dup = 1; break; }
        if (!dup) distinct++;
    }
    printf("%d\n", distinct);
    return 0;
}
"""

COUNT_DISTINCT_FAST = r"""
#include <stdio.h>
int a[100000]; char seen[100000];
int main(void) {
    int n;
    if (scanf("%d", &n) != 1) return 1;
    for (int i = 0; i < n; i++) scanf("%d", &a[i]);
    int distinct = 0;
    for (int i = 0; i < n; i++) if (!seen[a[i]]) { seen[a[i]] = 1; distinct++; }
    printf("%d\n", distinct);
    return 0;
}
"""

WRONG = COUNT_DISTINCT_FAST.replace('printf("%d\\n", distinct);', 'printf("%d\\n", distinct + 1);')


def test_generated_stdin_is_count_then_values():
    data = make_stdin("list[int]", 5).decode().split("\n")
    assert data[0] == "5" and len(data[1].split()) == 5
    assert make_stdin("sorted list[int]", 50).decode().split("\n")[1].split() == sorted(
        make_stdin("sorted list[int]", 50).decode().split("\n")[1].split(), key=int)
    assert make_stdin("int", 7) == b"7\n"
    assert make_stdin("list[int]", 9, seed=3) == make_stdin("list[int]", 9, seed=3)


def test_single_program_reports_sizes_memory_and_growth():
    payload = benchmark_program(COUNT_DISTINCT_SLOW, "c", ProgramSpec(sizes=(100, 1000, 4000), runs=2))
    run = payload["original"]
    assert run["ok"] and [r["n"] for r in run["results"]] == [100, 1000, 4000]
    assert all(r["peak_memory_bytes"] > 0 for r in run["results"])
    # measured from a small launcher, so the figure is the program's own and not the Python interpreter's
    assert all(r["peak_memory_bytes"] < 20 * 1024 * 1024 for r in run["results"])
    assert run["growth"]["exponent"] is not None
    assert payload["spec"]["optimization"] == "-O0"


def test_comparison_finds_speedup_and_same_output():
    payload = benchmark_program(COUNT_DISTINCT_SLOW, "c", ProgramSpec(sizes=(1000, 20000), runs=3),
                                against=COUNT_DISTINCT_FAST)
    assert payload["all_outputs_match"] is True
    assert payload["sizes"][-1]["speedup"] > 2


def test_comparison_flags_different_output():
    payload = benchmark_program(COUNT_DISTINCT_FAST, "c", ProgramSpec(sizes=(100,), runs=1), against=WRONG)
    assert payload["all_outputs_match"] is False


def test_stdin_files_are_used_as_given(tmp_path):
    small = tmp_path / "small.txt"
    small.write_text("3\n1 1 2\n")
    payload = benchmark_program(COUNT_DISTINCT_FAST, "c", ProgramSpec(stdin_files=(str(small),), runs=1))
    result = payload["original"]["results"][0]
    assert result["n"] == small.stat().st_size and result["output"]["input"] == "small.txt"
    assert payload["original"]["growth"] is None


def test_crash_and_build_errors():
    crash = "int main(void) { int *p = 0; return *p; }\n"
    run = benchmark_program(crash, "c", ProgramSpec(sizes=(10,), runs=1))["original"]
    assert not run["ok"] and run["error"]["error"] == "Crash"
    with pytest.raises(BenchmarkSpecError, match="does not build"):
        benchmark_program("int main(void) { return x; }\n", "c", ProgramSpec(sizes=(10,), runs=1))
    with pytest.raises(BenchmarkSpecError, match="no `main`"):
        benchmark_program("int f(void) { return 0; }\n", "c", ProgramSpec(sizes=(10,), runs=1))


@pytest.mark.parametrize("spec", [ProgramSpec(sizes=(10, 5)), ProgramSpec(input_kind="graph"),
                                  ProgramSpec(runs=0), ProgramSpec(optimization="9")])
def test_invalid_specs(spec):
    with pytest.raises(BenchmarkSpecError):
        spec.validate()


@pytest.mark.skipif(not shutil.which("c++") and not shutil.which("g++"), reason="no C++ compiler")
def test_cpp_program():
    src = "#include <iostream>\nint main(){int n; std::cin >> n; std::cout << n * 2 << '\\n';}\n"
    payload = benchmark_program(src, "cpp", ProgramSpec(input_kind="int", sizes=(1, 2), runs=1))
    assert payload["original"]["ok"]
