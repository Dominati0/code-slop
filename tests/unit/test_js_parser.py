"""Language detection and Tree-sitter parsing for JavaScript / TypeScript."""

import pytest
from codeslop_engine import SUPPORTED_LANGUAGES, UnsupportedLanguageError, analyze, detect_language
from codeslop_engine import parser as parser_module


@pytest.mark.parametrize(("filename", "language"), [
    ("a.js", "javascript"), ("a.mjs", "javascript"), ("a.cjs", "javascript"), ("a.jsx", "javascript"),
    ("a.ts", "typescript"), ("a.tsx", "typescript"), ("a.mts", "typescript"), ("a.cts", "typescript"),
])
def test_extensions(filename, language):
    assert detect_language(filename) == language


def test_node_shebang():
    assert detect_language(None, "#!/usr/bin/env node\nconsole.log(1)\n") == "javascript"


def test_supported_when_tree_sitter_is_installed():
    assert SUPPORTED_LANGUAGES == ("python", "javascript", "typescript", "c", "cpp", "java", "go")


def test_valid_js_parses():
    report = analyze("export const add = (a, b) => a + b;\n", filename="a.js")
    assert report.parsed and report.language == "javascript" and report.syntax_error is None


def test_jsx_in_js_parses():
    assert analyze("const App = () => <div className='x'>{1}</div>;\n", filename="App.jsx").parsed


def test_syntax_error_reports_first_problem():
    report = analyze("const ok = 1;\nfunction f( {\n  return 1;\n}\n", filename="a.js")
    assert not report.parsed and report.metrics is None and report.score is None
    assert report.syntax_error.line == 2
    assert report.syntax_error.text == "function f( {"


def test_missing_token_is_named():
    report = analyze("function f() {\n  return 1;\n", filename="a.js")
    assert not report.parsed
    assert "`}`" in report.syntax_error.message


def test_typescript_syntax_is_rejected_in_js():
    assert not analyze("let x: number = 1;\n", filename="a.js").parsed
    assert analyze("let x: number = 1;\n", filename="a.ts").parsed


def test_ts_snippet_without_extension_tries_tsx_too():
    tsx = "export const A = (p: { n: number }) => <b>{p.n}</b>;\n"
    assert analyze(tsx, language="typescript").parsed
    assert not analyze(tsx, filename="a.ts").parsed  # `.ts` means no JSX
    assert analyze(tsx, filename="a.tsx").parsed
    cast = "const n = <number>value;\n"  # angle-bracket casts are TypeScript-only, not TSX
    assert analyze(cast, language="typescript").parsed


def test_without_the_extra_js_is_unsupported_with_an_install_hint(monkeypatch):
    monkeypatch.setattr(parser_module, "SUPPORTED_LANGUAGES", ("python",))
    with pytest.raises(UnsupportedLanguageError, match=r"codeslop-engine\[javascript\]"):
        analyze("let x = 1;\n", filename="a.js")


def test_non_ascii_source():
    report = analyze("const s = 'héllo';\nconst unused = () => { const ü = 1; };\n", filename="a.js")
    assert report.parsed
    finding = next(f for f in report.findings if f.rule_id == "CS001")
    assert finding.location.line == 2
