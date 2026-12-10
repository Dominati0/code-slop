import pytest
from codeslop_engine import UnsupportedLanguageError, detect_language
from codeslop_engine.parser import parse


@pytest.mark.parametrize(
    ("filename", "expected"),
    [("main.py", "python"), ("lib.PYI", "python"), ("app.ts", "typescript"), ("x.cpp", "cpp"), ("README", "unknown")],
)
def test_detect_language_by_extension(filename, expected):
    assert detect_language(filename) == expected


def test_detect_language_by_shebang():
    assert detect_language("script", "#!/usr/bin/env python3\nprint(1)\n") == "python"


def test_parse_valid_python_returns_tree():
    result = parse("x = 1\n", "python")
    assert result.ok and result.error is None


def test_parse_syntax_error_is_structured():
    result = parse("def broken(:\n    pass\n", "python")
    assert not result.ok
    assert result.error.line == 1
    assert result.error.message


def test_parse_unsupported_language_raises():
    with pytest.raises(UnsupportedLanguageError):
        parse("class Main {}", "java")
