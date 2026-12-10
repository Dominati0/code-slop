"""Rules taught by the slop corpus (CS031 onwards): each fires on its pattern and stays quiet on look-alikes."""

import textwrap

import pytest
from codeslop_engine import AnalysisReport, analyze
from codeslop_engine.placeholders import placeholder_phrase, skips_file
from codeslop_engine.rules import rule_languages

EVERY = ["python", "javascript", "typescript", "c", "cpp"]


def code(source: str, filename: str) -> AnalysisReport:
    report = analyze(textwrap.dedent(source), filename=filename)
    assert report.parsed, report.syntax_error
    return report


def lines(source: str, filename: str, rule_id: str) -> list[int]:
    return [f.location.line for f in code(source, filename).findings if f.rule_id == rule_id]


# CS031 placeholder-code ------------------------------------------------------------------------------------

def test_cs031_languages():
    assert rule_languages("CS031") == EVERY


@pytest.mark.parametrize("comment", [
    "In a real application, you would query the database here.",
    "In a real-world scenario this would call the payment API",
    "For demonstration purposes, we return mock data.",
    "TODO: Replace with actual API call",
    "Add your logic here",
    "Placeholder implementation - replace with your email service",
    "Simulate API call",
    "Return dummy data for now",
    "This is a mock implementation",
    "TODO: implement actual sensor reading logic",
])
def test_cs031_phrases(comment):
    assert placeholder_phrase(f"# {comment}")


@pytest.mark.parametrize("comment", [
    "lodash placeholder value for partial application",
    "For the sake of simplicity we only support UTF-8.",
    "Array syntax is used in these examples for illustration purposes.",
    "In a real terminal the cursor is hidden.",
    "TODO: handle EINTR",
    "Mock the clock in tests",
])
def test_cs031_ignores_ordinary_comments(comment):
    assert placeholder_phrase(f"// {comment}") is None


def test_cs031_multi_line_comment_is_one_sentence():
    assert placeholder_phrase("# In a real application,\n# you would cache this.")


@pytest.mark.parametrize(("source", "filename", "expected"), [
    ("def f():\n    # For demonstration purposes, return a constant\n    return 42\n", "a.py", [2]),
    ('def f():\n    """In a real app, this would hit the API."""\n    return {}\n', "a.py", [2]),
    ("function f() {\n  // TODO: Replace with actual API call\n  return { ok: true };\n}\n", "a.js", [2]),
    ("const f = async () => {\n  // simulate network delay\n  return 1;\n};\n", "a.ts", [2]),
    ("int f(void) {\n    /* dummy value for now */\n    return 42;\n}\n", "a.c", [2]),
    ("int f() {\n    // In a real implementation we would read the sensor\n    return 0;\n}\n", "a.cpp", [2]),
])
def test_cs031_reports_comments_inside_functions(source, filename, expected):
    assert lines(source, filename, "CS031") == expected


def test_cs031_one_finding_per_function():
    source = ("def f():\n    # For demonstration purposes only\n    x = 1\n    # Replace with actual logic\n"
              "    return x\n")
    assert lines(source, "a.py", "CS031") == [2]


@pytest.mark.parametrize(("source", "filename"), [
    # outside a function: describes a deliberate null object or a module
    ("# Placeholder implementation used in the browser.\nclass Null:\n    def get(self):\n        return None\n",
     "a.py"),
    ("/** This is a placeholder implementation for platforms without support. */\n"
     "export class NullService { get() { return []; } }\n", "a.ts"),
])
def test_cs031_ignores_comments_outside_functions(source, filename):
    assert lines(source, filename, "CS031") == []


@pytest.mark.parametrize("filename", [
    "tests/test_api.py", "src/api.test.ts", "src/__tests__/api.js", "examples/demo.c", "docs/snippet.py",
    "lib/user_test.py", "Modules/_testcapimodule.c", "src/api.spec.js", "conftest.py",
])
def test_cs031_skips_test_and_example_files(filename):
    assert skips_file(filename)
    ext = filename.rsplit(".", 1)[1]
    source = {"py": "def f():\n    # mock data for now\n    return 1\n",
              "c": "int f(void) {\n    /* mock data for now */\n    return 1;\n}\n"}.get(
        ext, "function f() {\n  // mock data for now\n  return 1;\n}\n")
    assert lines(source, filename, "CS031") == []


def test_cs031_keeps_ordinary_source_files():
    assert not skips_file("src/testament.py")
    assert not skips_file("src/latest.py")
    assert not skips_file("app/contest_results.js")


# CS023 redundant-temporary (Python and JavaScript ports) ---------------------------------------------------

@pytest.mark.parametrize(("source", "filename", "expected"), [
    ("def f(a):\n    result = a + 1\n    return result\n", "a.py", [2]),
    ("def f(a):\n    if a:\n        x = g(a)\n        return x\n    return None\n", "a.py", [3]),
    ("async def f(c):\n    data = await c.get()\n    return data\n", "a.py", [2]),
    ("function f(a) {\n  const r = a + 1;\n  return r;\n}\n", "a.js", [2]),
    ("const f = (a) => {\n  let r = a.trim();\n  return r;\n};\n", "a.ts", [2]),
    ("class A { m() {\n  const v = this.x * 2;\n  return v;\n} }\n", "a.js", [2]),
])
def test_cs023_reports_value_assigned_then_returned(source, filename, expected):
    assert lines(source, filename, "CS023") == expected


@pytest.mark.parametrize(("source", "filename"), [
    ("def f(x):\n    x = x + 1\n    return x\n", "a.py"),  # the old value is part of the expression
    ("def f():\n    global n\n    n = 1\n    return n\n", "a.py"),
    ("def f():\n    v = 1\n    def g():\n        return v\n    v = 2\n    return v\n", "a.py"),  # closure
    ("def f(a):\n    r = a + 1\n    log(r)\n    return r\n", "a.py"),
    ("def f(a):\n    x: int = a\n    return x\n", "a.py"),  # annotated: the type may be the point
    ("def f(a):\n    a.b = 1\n    return a\n", "a.py"),
    ("function f(a) {\n  const r: number = a;\n  return r;\n}\n", "a.ts"),  # typed declaration
    ("function f() {\n  const self = { get: () => self };\n  return self;\n}\n", "a.js"),
    ("function f() {\n  const [a] = g();\n  return a;\n}\n", "a.js"),
    ("function f(a) {\n  r = a + 1;\n  return r;\n}\n", "a.js"),  # assignment to an outer variable
    ("async function f() {\n  await using res = open();\n  return res;\n}\n", "a.ts"),
])
def test_cs023_ignores_look_alikes(source, filename):
    assert lines(source, filename, "CS023") == []


# CS032 useless-catch ---------------------------------------------------------------------------------------

def test_cs032_languages():
    assert rule_languages("CS032") == ["python", "javascript", "typescript", "cpp"]


@pytest.mark.parametrize(("source", "filename", "expected"), [
    ("def f():\n    try:\n        g()\n    except Exception as e:\n        raise e\n", "a.py", [4]),
    ("def f():\n    try:\n        g()\n    except ValueError:\n        raise\n    except KeyError:\n        raise\n",
     "a.py", [4]),
    ("def f():\n    try:\n        g()\n    except ValueError:\n        raise\n    finally:\n        h()\n",
     "a.py", [4]),
    ("function f() {\n  try {\n    g();\n  } catch (err) {\n    throw err;\n  }\n}\n", "a.js", [4]),
    ("async function f() {\n  try { await g(); } catch (e) { throw e; } finally { h(); }\n}\n", "a.ts", [2]),
    ("void f() {\n  try { g(); } catch (...) { throw; }\n}\n", "a.cpp", [2]),
    ("void f() {\n  try { g(); }\n  catch (const std::exception& e) { throw e; }\n}\n", "a.cpp", [3]),
])
def test_cs032_reports_handlers_that_only_rethrow(source, filename, expected):
    assert lines(source, filename, "CS032") == expected


@pytest.mark.parametrize(("source", "filename"), [
    # a re-raising handler that shields a broader one is meaningful
    ("def f():\n    try:\n        g()\n    except ValueError:\n        raise\n    except Exception:\n        log()\n",
     "a.py"),
    ("def f():\n    try:\n        g()\n    except Exception as e:\n        raise RuntimeError('x') from e\n", "a.py"),
    ("def f():\n    try:\n        g()\n    except Exception as e:\n        log(e)\n        raise\n", "a.py"),
    ("def f(other):\n    try:\n        g()\n    except Exception:\n        raise other\n", "a.py"),
    ("function f() {\n  try { g(); } catch (e) { throw new Error('x', { cause: e }); }\n}\n", "a.js"),
    ("function f() {\n  try { g(); } catch (e) { console.error(e); throw e; }\n}\n", "a.js"),
    ("function f(x) {\n  try { g(); } catch (e) { throw x; }\n}\n", "a.js"),
    ("void f() {\n  try { g(); } catch (const A&) { throw; } catch (...) { handle(); }\n}\n", "a.cpp"),
    ("void f() {\n  try { g(); } catch (...) { cleanup(); throw; }\n}\n", "a.cpp"),
])
def test_cs032_ignores_handlers_that_do_something(source, filename):
    assert lines(source, filename, "CS032") == []


# CS033 strlen-in-loop-condition ----------------------------------------------------------------------------

def test_cs033_languages():
    assert rule_languages("CS033") == ["c", "cpp"]


@pytest.mark.parametrize(("source", "filename", "expected"), [
    ("int f(const char *s) {\n  int n = 0;\n  for (size_t i = 0; i < strlen(s); i++) n += s[i] == 'a';\n"
     "  return n;\n}\n", "a.c", [3]),
    ("void f(char *s) {\n  for (int i = 0; i < (int)strlen(s); i++)\n    s[i] = toupper(s[i]);\n}\n", "a.c", [2]),
    ("void f(char *s) {\n  int i = 0;\n  while (i < strlen(s)) { putchar(s[i]); i++; }\n}\n", "a.c", [3]),
    ("void f(const char *s) {\n  for (size_t i = 0; i < std::strlen(s); ++i) log(s);\n}\n", "a.cpp", [2]),
    ("int f(struct S *p) {\n  int n = 0;\n  for (int i = 0; i < strlen(p->name); i++) n++;\n  return n;\n}\n",
     "a.c", [3]),
])
def test_cs033_reports_strlen_in_condition(source, filename, expected):
    assert lines(source, filename, "CS033") == expected


@pytest.mark.parametrize(("body", "severity", "confidence"), [
    ("s[i] = 'x';", "medium", 0.9),  # a write: the compiler cannot hoist strlen
    ("g(s[i]);", "medium", 0.9),  # an opaque call: neither
    ("n += isdigit(s[i]);", "low", 0.6),  # read-only with pure calls: -O2 hoists it
])
def test_cs033_severity_follows_whether_a_compiler_can_hoist_the_call(body, severity, confidence):
    report = code(f"void f(char *s) {{\n  int n = 0;\n  for (int i = 0; i < strlen(s); i++) {body}\n}}\n", "a.c")
    (finding,) = [f for f in report.findings if f.rule_id == "CS033"]
    assert (finding.severity.value, finding.confidence) == (severity, confidence)


@pytest.mark.parametrize("source", [
    # the loop truncates the string
    "void f(char *s) {\n  for (int i = 0; i < strlen(s); i++) if (s[i] == ',') s[i] = '\\0';\n}\n",
    # the string is replaced
    "void f(char *s) {\n  while (strlen(s) > 3) s = s + 1;\n}\n",
    "void f(char *s) {\n  while (strlen(s) > 3) s++;\n}\n",
    # passed to a function that may change it
    "void f(char *s) {\n  for (int i = 0; i < strlen(s); i++) trim(s);\n}\n",
    "void f(char *s) {\n  while (strlen(s) > 0) strcpy(s, s + 1);\n}\n",
    # a field, and a call that may reach it
    "void f(struct S *p) {\n  for (int i = 0; i < strlen(p->name); i++) refresh();\n}\n",
    # the length is computed once
    "void f(const char *s) {\n  for (size_t i = 0, n = strlen(s); i < n; i++) g(s[i]);\n}\n",
    "void f(const char *s) {\n  size_t n = strlen(s);\n  for (size_t i = 0; i < n; i++) g(s[i]);\n}\n",
])
def test_cs033_ignores_loops_that_may_change_the_length(source):
    assert lines(source, "a.c", "CS033") == []


def test_cs033_const_string_passed_to_unknown_function_is_still_reported():
    source = "void f(const char *mode) {\n  for (int i = 0; i < strlen(mode); i++) report(mode, i);\n}\n"
    assert lines(source, "a.c", "CS033") == [2]
