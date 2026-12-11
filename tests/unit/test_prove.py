"""--prove: original and fixed code measured on the same input."""

import shutil

import pytest
from codeslop_bench.prove import prove_program, prove_python

SLOW_PY = "def smallest(xs):\n    return sorted(xs)[0]\n"
FAST_PY = "def smallest(xs):\n    return min(xs)\n"


def test_python_function_is_measured_with_an_input_it_accepts():
    [proof] = prove_python(SLOW_PY, FAST_PY, ["smallest"])
    assert proof.ok and proof.same_output is True
    assert proof.speedup is not None and proof.speedup > 1
    assert "smallest(list[int])" in proof.detail


def test_python_function_with_two_arguments_is_not_measured():
    [proof] = prove_python("def f(a, b):\n    return a\n", "def f(a, b):\n    return a\n", ["f"])
    assert not proof.ok and "one argument" in proof.detail


def test_python_different_output_is_reported():
    [proof] = prove_python(SLOW_PY, "def smallest(xs):\n    return max(xs)\n", ["smallest"])
    assert proof.ok and proof.same_output is False


SLOW_C = """#include <stdio.h>
#include <string.h>
static char text[400000];
int main(void) {
    if (!fgets(text, sizeof text, stdin)) return 1;
    int spaces = 0;
    for (int i = 0; i < strlen(text); i++) if (text[i] == ' ') spaces++;
    printf("%d\\n", spaces);
    return 0;
}
"""


@pytest.mark.skipif(not shutil.which("cc") and not shutil.which("gcc"), reason="no C compiler")
def test_c_program_is_built_and_run_on_the_same_input():
    fast = SLOW_C.replace("for (int i = 0; i < strlen(text); i++)",
                          "size_t len = strlen(text);\n    for (int i = 0; i < len; i++)")
    proof = prove_program(SLOW_C, fast, "c", stdin=b"ab " * 30000)
    assert proof.ok and proof.same_output is True and proof.speedup > 2


@pytest.mark.skipif(not shutil.which("cc") and not shutil.which("gcc"), reason="no C compiler")
def test_c_program_too_fast_to_measure_says_so():
    proof = prove_program(SLOW_C, SLOW_C, "c", stdin=b"a b\n")
    assert not proof.ok and "too fast" in proof.detail and proof.same_output is True
