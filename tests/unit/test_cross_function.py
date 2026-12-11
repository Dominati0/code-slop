"""Buffer sizes followed across functions: a pointer parameter takes the size every caller in the file passes."""

import textwrap

from codeslop_engine import analyze
from codeslop_engine.fixes import fix_source


def run(source: str):
    return analyze(textwrap.dedent(source), filename="lab.c")


def found(report, rule_id):
    return [f for f in report.findings if f.rule_id == rule_id]


READ = """
    #include <stdio.h>
    static void read_line(char *buf) {
        fgets(buf, 100, stdin);
        scanf("%99s", buf);
    }
    int main(void) {
        char line[40];
        read_line(line);
        puts(line);
        return 0;
    }
"""


def test_sizes_too_large_for_every_caller_are_reported():
    report = run(READ)
    messages = [f.message for f in found(report, "CS029")]
    assert len(messages) == 2
    assert all("the call on line 9 passes `line[40]`" in m for m in messages)


def test_size_flows_through_more_than_one_call():
    report = run("""
        #include <stdio.h>
        static void inner(char *b) { scanf("%99s", b); }
        static void outer(char *p) { inner(p); }
        int main(void) { char s[10]; outer(s); puts(s); return 0; }
    """)
    assert "`p` (10 bytes from its own callers)" in found(report, "CS029")[0].message


def test_no_claim_when_a_caller_passes_an_unknown_buffer():
    report = run("""
        #include <stdio.h>
        #include <stdlib.h>
        static void read_line(char *buf) { fgets(buf, 100, stdin); }
        int main(void) {
            char a[40];
            char *b = malloc(200);
            read_line(a);
            read_line(b);
            return 0;
        }
    """)
    assert found(report, "CS029") == []


def test_no_claim_when_the_function_address_is_taken():
    report = run("""
        #include <stdio.h>
        static void read_line(char *buf) { fgets(buf, 100, stdin); }
        void (*reader)(char *) = read_line;
        int main(void) { char a[40]; read_line(a); return 0; }
    """)
    assert found(report, "CS029") == []


def test_no_claim_when_the_parameter_is_moved():
    report = run("""
        #include <stdio.h>
        static void read_line(char *buf) { buf += 1; fgets(buf, 100, stdin); }
        int main(void) { char a[40]; read_line(a); return 0; }
    """)
    assert found(report, "CS029") == []


def test_widths_that_fit_every_caller_are_not_reported():
    report = run("""
        #include <stdio.h>
        static void read_word(char *buf) { scanf("%19s", buf); }
        int main(void) { char a[20]; char b[50]; read_word(a); read_word(b); return 0; }
    """)
    assert found(report, "CS029") == []


def test_strcpy_from_a_buffer_that_always_fits_is_not_reported():
    report = run("""
        #include <string.h>
        static char saved[64];
        static void keep(const char *s) { strcpy(saved, s); }
        static void copy(char *dst) { char src[16] = "x"; strcpy(dst, src); }
        int main(void) {
            char a[16], b[64], big[100];
            keep(a); keep(b);
            copy(big);
            return 0;
        }
    """)
    assert found(report, "CS028") == []


def test_strcpy_from_a_buffer_that_may_not_fit_is_reported():
    report = run("""
        #include <string.h>
        static char saved[64];
        static void keep(const char *s) { strcpy(saved, s); }
        int main(void) { char a[16], b[128]; keep(a); keep(b); return 0; }
    """)
    assert len(found(report, "CS028")) == 1


def test_unbounded_scanf_suggestion_names_the_callers_size():
    report = run("""
        #include <stdio.h>
        static void read_name(char *buf) { scanf("%s", buf); }
        int main(void) { char name[50]; read_name(name); return 0; }
    """)
    assert "use `%49s`" in found(report, "CS028")[0].suggestion


def test_fixes_use_the_callers_size_but_never_sizeof_a_pointer():
    result = fix_source(textwrap.dedent(READ), filename="lab.c")
    assert "fgets(buf, 40, stdin);" in result.fixed and 'scanf("%39s", buf);' in result.fixed
    assert "sizeof buf" not in result.fixed
