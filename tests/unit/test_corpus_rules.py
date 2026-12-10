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
