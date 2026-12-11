"""Automatic fixes (`--fix`): only mechanical repairs, verified by re-analysis, never a broken file."""

import textwrap

import pytest
from codeslop_engine.fixes import Edit, Fix, apply_fixes, fix_source


def fixed(source: str, filename: str) -> str:
    return fix_source(textwrap.dedent(source), filename=filename).fixed


def rules(source: str, filename: str) -> list[str]:
    return [f.rule_id for f in fix_source(textwrap.dedent(source), filename=filename).applied]


# ── C ────────────────────────────────────────────────────────────────────────────────────────────────────


def test_scanf_gets_the_width_its_buffer_allows():
    out = fixed("""
        #include <stdio.h>
        #define N 50
        int main(void) {
            char name[N];
            char word[20];
            int age;
            scanf("%s %d %19s", name, &age, word);
            scanf("%[^\\n]", name);
            printf("%s %s %d\\n", name, word, age);
            return 0;
        }
    """, "a.c")
    assert 'scanf("%49s %d %19s", name, &age, word);' in out
    assert 'scanf("%49[^\\n]", name);' not in out  # escapes in the format: left alone


def test_scanf_into_a_pointer_of_unknown_size_is_not_touched():
    source = """
        #include <stdio.h>
        void read(char *buf) { scanf("%s", buf); }
    """
    assert rules(source, "a.c") == []


def test_too_large_width_and_size_are_shrunk():
    out = fixed("""
        #include <stdio.h>
        int main(void) {
            char s[10];
            scanf("%99s", s);
            fgets(s, 100, stdin);
            puts(s);
            return 0;
        }
    """, "a.c")
    assert 'scanf("%9s", s);' in out and "fgets(s, sizeof s, stdin);" in out


def test_gets_becomes_fgets_and_the_newline_is_stripped():
    result = fix_source(textwrap.dedent("""
        #include <stdio.h>
        int main(void) {
            char line[80];
            gets(line);
            puts(line);
            return 0;
        }
    """), filename="a.c")
    assert "fgets(line, sizeof line, stdin);\n    line[strcspn(line, \"\\n\")] = '\\0';" in result.fixed
    assert "#include <string.h>" in result.fixed  # strcspn needs it
    assert all(f.resolved for f in result.applied if not f.support)


def test_sprintf_strcpy_strcat_get_bounded():
    out = fixed("""
        #include <stdio.h>
        #include <string.h>
        void f(const char *a, const char *b) {
            char out[30];
            sprintf(out, "%s!", a);
            strcpy(out, a);
            strcat(out, b);
            puts(out);
        }
    """, "a.c")
    assert 'snprintf(out, sizeof out, "%s!", a);' in out
    assert 'snprintf(out, sizeof out, "%s", a);' in out
    assert "strncat(out, b, sizeof out - strlen(out) - 1);" in out


def test_strlen_is_hoisted_only_when_the_length_cannot_change():
    out = fixed("""
        #include <ctype.h>
        #include <string.h>
        void up(char *s) {
            for (int i = 0; i < strlen(s); i++) {
                s[i] = toupper(s[i]);
            }
        }
        void shift(char *s) {
            for (int i = 0; i < strlen(s); i++) {
                s[i] -= 32;
            }
        }
    """, "a.c")
    assert "size_t len = strlen(s);\n    for (int i = 0; i < len; i++)" in out
    assert out.count("i < strlen(s)") == 1  # `s[i] -= 32` may write '\0': not hoisted


def test_two_hoists_in_one_function_get_different_names():
    out = fixed("""
        #include <string.h>
        int f(const char *a) {
            int n = 0;
            for (int i = 0; i < strlen(a); i++) n += a[i];
            for (int i = 0; i < strlen(a); i++) n -= a[i];
            return n;
        }
    """, "a.c")
    assert "size_t len = strlen(a);" in out and "size_t a_len = strlen(a);" in out


def test_null_check_before_free_and_unused_include_are_removed():
    out = fixed("""
        #include <stdlib.h>
        #include <math.h>
        void f(int *p) {
            if (p != NULL) {
                free(p);
            }
        }
    """, "a.c")
    assert "#include <math.h>" not in out
    assert "    free(p);\n}" in out


def test_endl_in_a_loop_becomes_newline():
    out = fixed("""
        #include <iostream>
        int main() {
            for (int i = 0; i < 3; i++) {
                std::cout << i << std::endl;
            }
            std::cout << "done" << std::endl;
        }
    """, "a.cpp")
    assert "std::cout << i << '\\n';" in out
    assert 'std::cout << "done" << std::endl;' in out  # outside the loop: untouched


# ── Python ───────────────────────────────────────────────────────────────────────────────────────────────


def test_python_fixes():
    out = fixed("""
        import os, sys
        from typing import Dict, List

        def f(xs: List[int]):
            try:
                return sorted(xs)[0] + int(len(xs)) + sorted(xs, reverse=True)[0]
            except:
                return list(sorted(xs))
    """, "a.py")
    assert out.splitlines()[1] == "from typing import List"
    assert "import os" not in out
    assert "min(xs) + len(xs) + max(xs)" in out
    assert "except Exception:" in out and "return sorted(xs)" in out


def test_bare_except_that_reraises_is_left_alone():
    source = """
        def f():
            try:
                g()
            except:
                cleanup()
                raise
    """
    assert rules(source, "a.py") == []


def test_last_by_key_is_not_rewritten_to_max():
    # ties: max() returns the first of equal keys, sorted(...)[-1] the last
    assert "sorted(" in fixed("def f(xs):\n    return sorted(xs, key=len)[-1]\n", "a.py")


def test_redundant_conversion_keeps_grouping():
    out = fixed("def f(x, y):\n    return bool(x in y) == True\n", "a.py")
    assert "(x in y) == True" in out


# ── Applying ─────────────────────────────────────────────────────────────────────────────────────────────


def test_overlapping_fixes_are_skipped_not_merged():
    a = Fix("X", 1, "a", (Edit(0, 3, "A"),))
    b = Fix("Y", 1, "b", (Edit(2, 5, "B"),))
    text, applied, skipped = apply_fixes("abcdef", [a, b])
    assert text == "Adef" and applied == [a] and skipped == [b]


@pytest.mark.parametrize("filename", ["clean.py", "a.js"])
def test_nothing_to_fix_changes_nothing(filename):
    result = fix_source("def f(x):\n    return x\n" if filename.endswith(".py") else "export const f = (x) => x;\n",
                        filename=filename)
    assert not result.changed and result.applied == []
