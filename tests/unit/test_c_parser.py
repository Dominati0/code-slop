"""C and C++ parsing: language detection, grammar choice for headers, and the tolerance for macros."""

import pytest
from codeslop_engine import SUPPORTED_LANGUAGES, UnsupportedLanguageError, analyze, detect_language
from codeslop_engine import parser as parser_module


@pytest.mark.parametrize(("filename", "language"), [
    ("main.c", "c"), ("util.h", "c"), ("app.cpp", "cpp"), ("app.cc", "cpp"), ("app.cxx", "cpp"),
    ("app.c++", "cpp"), ("lib.hpp", "cpp"), ("lib.hh", "cpp"), ("lib.hxx", "cpp"), ("LIB.HPP", "cpp"),
])
def test_extensions(filename, language):
    assert detect_language(filename) == language


def test_supported_when_the_cpp_extra_is_installed():
    assert {"c", "cpp"} <= set(SUPPORTED_LANGUAGES)


def test_valid_c_and_cpp_parse():
    assert analyze("int add(int a, int b) { return a + b; }\n", filename="a.c").parsed
    assert analyze("namespace n { template <typename T> T id(T x) { return x; } }\n", filename="a.cpp").parsed


def test_header_falls_back_to_the_cpp_grammar():
    report = analyze("class Box {\n public:\n  int size() const { return n_; }\n private:\n  int n_ = 0;\n};\n",
                     filename="box.h")
    assert report.parsed and report.language == "c"
    assert [f.qualified_name for f in report.metrics.functions] == ["Box::size"]
    assert not any("could not read" in line for line in report.score.limitations)


def test_garbage_is_a_syntax_error():
    report = analyze("this is ) not ( C at all ;; {{{\n" * 3, filename="a.c")
    assert report.parsed is False
    assert report.syntax_error.line >= 1 and report.syntax_error.message


def test_a_few_unreadable_macros_are_tolerated_and_reported():
    source = (
        "LUA_API int lua_gettop(lua_State *L) {\n"
        "  return 1;\n"
        "}\n"
        "int twice(int x) { return 2 * x; }\n"
    )
    report = analyze(source, filename="lapi.c")
    assert report.parsed
    assert any("could not read" in line and "line(s) 1" in line for line in report.score.limitations)
    assert any("without the preprocessor" in line for line in report.score.limitations)
    twice = next(f for f in report.metrics.functions if f.name == "twice")
    assert twice.time_complexity.notation == "O(1)"


def test_function_containing_an_unreadable_spot_has_unknown_complexity():
    source = "void f(int n) {\n  int x GUARDED_BY(mu) = 0;\n  for (int i = 0; i < n; i++) x++;\n}\n"
    report = analyze(source, filename="a.cpp")
    assert report.parsed
    (fn,) = report.metrics.functions
    assert fn.time_complexity.notation is None
    assert "could not read part of this function" in fn.time_complexity.reasons[0]


def test_without_the_extra_c_is_unsupported_with_an_install_hint(monkeypatch):
    monkeypatch.setattr(parser_module, "SUPPORTED_LANGUAGES", ("python",))
    with pytest.raises(UnsupportedLanguageError, match=r"codeslop-engine\[cpp\]"):
        analyze("int x;\n", filename="a.c")


def test_language_override():
    report = analyze("int main(void) { return 0; }\n", language="c")
    assert report.language == "c" and report.parsed
