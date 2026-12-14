"""The CLI is a thin shell over the engine: same results, clear output, documented exit codes."""

import json
from pathlib import Path

import pytest
from codeslop_cli import __version__
from codeslop_cli.main import app
from codeslop_engine import analyze
from typer.testing import CliRunner

FIXTURES = Path(__file__).parent.parent / "fixtures" / "python"
SLOPPY = FIXTURES / "sloppy.py"
CLEAN = FIXTURES / "clean.py"


@pytest.fixture
def cli():
    runner = CliRunner(env={"COLUMNS": "160", "NO_COLOR": "1"})

    def invoke(*args: str, **kwargs):
        return runner.invoke(app, [str(a) for a in args], **kwargs)

    return invoke


def test_version(cli):
    result = cli("--version")
    assert result.exit_code == 0
    assert __version__ in result.stdout


def test_text_report_shows_score_findings_and_metrics(cli):
    result = cli("analyze", SLOPPY)
    assert result.exit_code == 0
    expected = analyze(SLOPPY.read_text(), filename=str(SLOPPY))
    assert f"{expected.score.overall:5.1f}" in result.stdout
    assert f"Findings ({len(expected.findings)}" in result.stdout
    for rule_id in {f.rule_id for f in expected.findings}:
        assert rule_id in result.stdout
    assert "OrderProcessor.process" in result.stdout and "O(n^2) (est.)" in result.stdout


def test_explain_adds_rationale_suggestions_and_reasoning(cli):
    result = cli("analyze", SLOPPY, "--explain")
    assert result.exit_code == 0
    assert "Why it matters" in result.stdout
    assert "Suggestion" in result.stdout
    assert "Score impact" in result.stdout
    assert "Complexity reasoning" in result.stdout
    assert "derived from the outer loop variable" in result.stdout


def test_clean_file_has_no_findings(cli):
    result = cli("analyze", CLEAN)
    assert result.exit_code == 0
    assert "No findings." in result.stdout and "100.0" in result.stdout


def test_json_for_one_file_matches_engine_exactly(cli):
    result = cli("analyze", SLOPPY, "--format", "json")
    assert result.exit_code == 0
    assert json.loads(result.stdout) == analyze(SLOPPY.read_text(), filename=str(SLOPPY)).to_dict()


def test_json_for_directory_wraps_reports_with_summary(cli):
    result = cli("analyze", FIXTURES, "-f", "json")
    data = json.loads(result.stdout)
    assert data["summary"]["files"] == 2 == len(data["reports"])
    assert {Path(r["filename"]).name for r in data["reports"]} == {"clean.py", "sloppy.py"}


def test_output_file_receives_json(cli, tmp_path):
    out = tmp_path / "report.json"
    result = cli("analyze", SLOPPY, "--output", out)
    assert result.exit_code == 0
    assert json.loads(out.read_text())["filename"] == str(SLOPPY)
    assert "JSON report written" in result.stdout


def test_stdin(cli):
    result = cli("analyze", "-", "-f", "json", input="def f(a=[]):\n    return a\n")
    data = json.loads(result.stdout)
    assert data["filename"] is None and data["findings"][0]["rule_id"] == "CS014"


def test_missing_file_exits_2(cli):
    result = cli("analyze", "does-not-exist.py")
    assert result.exit_code == 2
    assert "no such file" in result.stderr


def test_unsupported_language_exits_2(cli, tmp_path):
    source = tmp_path / "main.rs"
    source.write_text("fn main() {}\n")
    result = cli("analyze", source)
    assert result.exit_code == 2
    assert "not supported yet" in result.stderr


def test_syntax_error_exits_3(cli, tmp_path):
    bad = tmp_path / "bad.py"
    bad.write_text("def f(:\n")
    result = cli("analyze", bad)
    assert result.exit_code == 3
    assert "Syntax error at line 1" in result.stdout


def test_fail_under_gate(cli):
    assert cli("analyze", SLOPPY, "--fail-under", "90").exit_code == 1
    assert cli("analyze", CLEAN, "--fail-under", "90").exit_code == 0


def test_fail_on_severity_gate(cli):
    assert cli("analyze", SLOPPY, "--fail-on", "medium").exit_code == 1
    assert cli("analyze", SLOPPY, "--fail-on", "high").exit_code == 0
    assert cli("analyze", CLEAN, "--fail-on", "low").exit_code == 0


def test_rules_command_lists_catalogue(cli):
    result = cli("rules")
    assert result.exit_code == 0
    assert "CS001" in result.stdout and "CS017" in result.stdout
    assert "py, js, ts" in result.stdout


# --- JavaScript / TypeScript -------------------------------------------------------------------

JS_SLOPPY = FIXTURES.parent / "javascript" / "sloppy.js"


def test_js_file_json_matches_engine_exactly(cli):
    result = cli("analyze", JS_SLOPPY, "-f", "json")
    assert result.exit_code == 0
    assert json.loads(result.stdout) == analyze(JS_SLOPPY.read_text(), filename=str(JS_SLOPPY)).to_dict()


def test_js_text_report_keeps_brackets_in_messages(cli):
    result = cli("analyze", JS_SLOPPY)
    assert result.exit_code == 0
    assert "`prices[i]`" in result.stdout  # Rich must not eat `[i]` as markup


def test_js_explain_shows_complexity_reasoning(cli):
    result = cli("analyze", JS_SLOPPY, "--explain")
    assert result.exit_code == 0
    assert "O(n^2) (est.)" in result.stdout
    assert "scans an array (O(n))" in result.stdout


C_SLOPPY = FIXTURES.parent / "c" / "sloppy.c"
CPP_SLOPPY = FIXTURES.parent / "cpp" / "sloppy.cpp"


def test_c_and_cpp_files_json_match_engine_exactly(cli):
    for path in (C_SLOPPY, CPP_SLOPPY):
        result = cli("analyze", path, "-f", "json")
        assert result.exit_code == 0
        assert json.loads(result.stdout) == analyze(path.read_text(), filename=str(path)).to_dict()


def test_cpp_explain_shows_complexity_reasoning(cli):
    result = cli("analyze", CPP_SLOPPY, "--explain")
    assert result.exit_code == 0
    assert "O(n^2) (est.)" in result.stdout
    assert "visits every element of its range" in result.stdout


def test_directory_walk_includes_c_and_cpp(cli, tmp_path):
    (tmp_path / "a.c").write_text("int f(void) { return 0; }\n")
    (tmp_path / "b.hpp").write_text("inline int g() { return 1; }\n")
    data = json.loads(cli("analyze", tmp_path, "-f", "json").stdout)
    assert sorted(Path(r["filename"]).name for r in data["reports"]) == ["a.c", "b.hpp"]


def test_stdin_with_language(cli):
    result = cli("analyze", "-", "-l", "typescript", "-f", "json", input="const x: number = 1;\n")
    data = json.loads(result.stdout)
    assert data["language"] == "typescript" and data["parsed"] is True


def test_language_option_is_for_stdin_only(cli):
    result = cli("analyze", JS_SLOPPY, "-l", "javascript")
    assert result.exit_code == 2
    assert "stdin" in result.stderr


def test_js_syntax_error_exits_3(cli, tmp_path):
    bad = tmp_path / "bad.ts"
    bad.write_text("function f( {\n")
    result = cli("analyze", bad)
    assert result.exit_code == 3


# --- codeslop bench ----------------------------------------------------------------------------

SLOW_SRC = (
    "def dedupe(items):\n    seen = []\n    for x in items:\n        if x not in seen:\n"
    "            seen.append(x)\n    return seen\n"
)


@pytest.fixture
def versions(tmp_path):
    slow = tmp_path / "slow.py"
    slow.write_text(SLOW_SRC)
    fast = tmp_path / "fast.py"
    fast.write_text("def dedupe(items):\n    return list(dict.fromkeys(items))\n")
    wrong = tmp_path / "wrong.py"
    wrong.write_text("def dedupe(items):\n    return sorted(set(items))\n")
    return slow, fast, wrong


def test_bench_compares_versions(cli, versions):
    slow, fast, _ = versions
    result = cli("bench", slow, "-F", "dedupe", "--sizes", "10,100,1000", "--against", fast)
    assert result.exit_code == 0, result.output
    assert "speedup" in result.stdout and "observed growth" in result.stdout


def test_bench_json(cli, versions):
    slow, fast, _ = versions
    result = cli("bench", slow, "-F", "dedupe", "--sizes", "10,100", "--against", fast, "--format", "json")
    payload = json.loads(result.stdout)
    assert payload["all_outputs_match"] is True
    assert [row["n"] for row in payload["sizes"]] == [10, 100]


def test_bench_different_outputs_exit_4(cli, versions):
    slow, _, wrong = versions
    result = cli("bench", slow, "-F", "dedupe", "--sizes", "50", "--against", wrong)
    assert result.exit_code == 4
    assert "NO" in result.stdout


def test_bench_single_and_input_errors(cli, versions):
    slow, _, _ = versions
    assert cli("bench", slow, "-F", "dedupe", "--sizes", "10").exit_code == 0
    assert cli("bench", slow, "-F", "missing").exit_code == 2
    assert cli("bench", slow, "-F", "dedupe", "--sizes", "ten").exit_code == 2
    assert cli("bench", slow, "-F", "dedupe", "--input", "graph").exit_code == 2


def test_bench_sandbox_failure_exit_4(cli, tmp_path):
    bad = tmp_path / "bad.py"
    bad.write_text("import socket\ndef f(x):\n    return 1\n")
    result = cli("bench", bad, "-F", "f", "--sizes", "10")
    assert result.exit_code == 4
    assert "Blocked" in result.stdout


# --- --show-code: the file itself, annotated with the engine's findings ---------------------------------------


def _listing(stdout: str) -> str:
    return stdout.split("Your code", 1)[1]


def test_show_code_marks_flagged_lines_with_rule_and_fix(cli):
    result = cli("analyze", SLOPPY, "--show-code")
    assert result.exit_code == 0
    listing = _listing(result.stdout)
    report = analyze(SLOPPY.read_text(), filename=str(SLOPPY))
    source_lines = SLOPPY.read_text().splitlines()
    for f in report.findings:
        assert f"{f.severity.value.upper()} {f.rule_id} {f.message}"[:60] in " ".join(listing.split())
        assert f"▶ {source_lines[f.location.line - 1]}" in listing  # the flagged line itself, marked
    assert "fix: " in listing
    assert "^^" in listing  # columns of a one-line finding are underlined
    # A function with no finding inside it is ticked, not left ambiguous.
    clean = [fn for fn in report.metrics.functions
             if not any(fn.location.line <= f.location.line <= fn.location.end_line for f in report.findings)]
    assert clean
    for fn in clean:
        assert f"{fn.qualified_name}: no findings" in listing
    # The plain findings table is replaced by the listing (no duplicate list).
    assert "Run with --explain" in result.stdout


def test_show_code_works_for_every_language(cli):
    for lang, name in (("javascript", "sloppy.js"), ("c", "sloppy.c"), ("cpp", "sloppy.cpp"), ("java", "Sloppy.java"),
                       ("go", "sloppy.go")):
        path = FIXTURES.parent / lang / name
        result = cli("analyze", path, "-c")
        assert result.exit_code == 0, lang
        report = analyze(path.read_text(), filename=str(path))
        for f in report.findings:
            assert f.rule_id in _listing(result.stdout)


def test_show_code_collapses_clean_stretches_of_long_files(cli, tmp_path):
    clean_fns = [f"def f{i}(x):\n    y = x + {i}\n    print(y)\n    return y * 2\n\n" for i in range(14)]
    path = tmp_path / "long.py"
    path.write_text("".join(clean_fns[:7]) + "def bad(flag):\n    unused = 1\n    return flag\n\n"
                    + "".join(clean_fns[7:]))
    collapsed = _listing(cli("analyze", path, "--show-code").stdout)
    assert "lines with no findings" in collapsed and "--full-code" in collapsed
    assert "▶     unused = 1" in collapsed
    assert "y = x + 3" not in collapsed  # body of a clean function is hidden ...
    assert "f3: no findings" in collapsed  # ... but its header still says it is fine

    full = _listing(cli("analyze", path, "--full-code").stdout)
    assert "lines with no findings" not in full
    assert all(f"y = x + {i}" in full for i in range(14))


def test_short_files_are_never_collapsed(cli):
    listing = _listing(cli("analyze", SLOPPY, "--show-code").stdout)
    assert "lines with no findings" not in listing
    assert len(SLOPPY.read_text().splitlines()) <= 60


def test_show_code_points_at_syntax_error(cli):
    result = cli("analyze", "-", "--show-code", input="x = 1\ndef f(:\n    pass\n")
    assert result.exit_code == 3
    listing = _listing(result.stdout)
    assert "▶ def f(:" in listing and "^ syntax error" in listing


def test_explain_includes_annotated_code_and_json_is_unchanged(cli):
    for args in (("--explain",), ("--show-code", "--explain")):
        both = cli("analyze", SLOPPY, *args)
        assert "Your code" in both.stdout and "Why it matters" in both.stdout
        listing = _listing(both.stdout)
        assert "▶ " in listing and "fix: " in listing and "add: no findings" in listing
    assert "Your code" not in cli("analyze", SLOPPY).stdout  # the plain report stays short
    plain = json.loads(cli("analyze", SLOPPY, "--format", "json").stdout)
    with_flag = json.loads(cli("analyze", SLOPPY, "--format", "json", "--show-code").stdout)
    assert plain == with_flag


def test_show_code_handles_tabs_and_empty_input(cli):
    result = cli("analyze", "-", "-c", input="def f(x):\n\tif x == True:\n\t\treturn 1\n")
    listing = _listing(result.stdout)
    assert "▶     if x == True:" in listing  # tab expanded, caret line aligned under the comparison
    assert "\n   │        ^^^^^^^^^" in listing
    assert "Your code" not in cli("analyze", "-", "-c", input="").stdout


GOOD_C = """#include <stdio.h>
int main(void) {
    char name[50];
    if (scanf("%49s", name) != 1) {
        return 1;
    }
    return 0;
}
"""


def test_show_code_marks_good_practices_with_a_tick(cli):
    result = cli("analyze", "-", "-l", "c", "--show-code", input=GOOD_C)
    assert result.exit_code == 0
    listing = _listing(result.stdout)
    assert '✓     if (scanf("%49s", name) != 1) {' in listing
    assert "✓ GOOD GP001" in listing and "`name[50]`" in listing and "✓ GOOD GP003" in listing
    explain = _listing(cli("analyze", "-", "-l", "c", "--explain", input=GOOD_C).stdout)
    assert "✓ GOOD GP001" in explain


def test_plain_report_lists_strengths_and_rules_lists_checks(cli):
    plain = cli("analyze", "-", "-l", "c", input=GOOD_C).stdout
    assert "Done right (2, not part of the score)" in plain and "GP001" in plain
    rules = cli("rules").stdout
    assert "Good practices recognised" in rules and "bounded-scanf" in rules


# ── --fix ────────────────────────────────────────────────────────────────────────────────────────────────

LAB = """#include <stdio.h>

int main(void) {
    char name[50];
    scanf("%s", name);
    printf("%s\\n", name);
    return 0;
}
"""


def test_fix_shows_a_diff_and_writes_nothing_without_yes(cli, tmp_path):
    lab = tmp_path / "a.c"
    lab.write_text(LAB)
    result = cli("analyze", lab, "--fix")
    assert result.exit_code == 0
    assert "Automatic fixes (1)" in result.stdout
    assert '+    scanf("%49s", name);' in result.stdout
    assert "Nothing was written" in result.stdout
    assert lab.read_text() == LAB


def test_fix_yes_writes_the_fixed_file(cli, tmp_path):
    lab = tmp_path / "a.c"
    lab.write_text(LAB)
    result = cli("analyze", lab, "--fix", "--yes")
    assert result.exit_code == 0
    assert "Fixed 1 finding" in result.stdout
    assert 'scanf("%49s", name);' in lab.read_text()


def test_fix_json_lists_the_edits(cli, tmp_path):
    lab = tmp_path / "a.c"
    lab.write_text(LAB)
    result = cli("analyze", lab, "--fix", "--format", "json")
    payload = json.loads(result.stdout)
    applied = payload["fixes"]["applied"]
    assert [f["rule_id"] for f in applied] == ["CS028"]
    assert applied[0]["edits"] == [{"start": {"line": 5, "column": 13}, "end": {"line": 5, "column": 13},
                                    "text": "49"}]
    assert lab.read_text() == LAB


# ── --learn ──────────────────────────────────────────────────────────────────────────────────────────────


def test_learn_teaches_each_kind_of_finding_with_answers_last(cli, tmp_path):
    lab = tmp_path / "a.c"
    lab.write_text(LAB)
    result = cli("analyze", lab, "--learn", "--lang", "id")
    assert result.exit_code == 0
    out = result.stdout
    assert "Belajar" in out and "Konsep" in out and "Latihan 1" in out
    assert out.index("Latihan 1") < out.index("Kunci jawaban")
    assert 'scanf("%29s", city);' in out[out.index("Kunci jawaban"):]


def test_learn_in_json_lists_lessons(cli, tmp_path):
    lab = tmp_path / "a.c"
    lab.write_text(LAB)
    payload = json.loads(cli("analyze", lab, "--learn", "--lang", "en", "-f", "json").stdout)
    assert payload["lessons"][0]["rule_id"] == "CS028"
    assert payload["lessons"][0]["exercise_language"] == "c" and "buffer" in payload["lessons"][0]["concept"]


def test_fix_prove_reports_a_measured_speedup(cli, tmp_path):
    slow = tmp_path / "slow.py"
    slow.write_text("def smallest(xs):\n    return sorted(xs)[0]\n")
    result = cli("analyze", slow, "--fix", "--prove")
    assert result.exit_code == 0
    assert "Measured speedup" in result.stdout and "smallest:" in result.stdout and "same output" in result.stdout


def test_prove_needs_fix(cli):
    assert cli("analyze", SLOPPY, "--prove").exit_code == 2


def test_java_and_go_files_json_match_engine_exactly(cli):
    for path in (FIXTURES.parent / "java" / "Sloppy.java", FIXTURES.parent / "go" / "sloppy.go"):
        result = cli("analyze", path, "--format", "json")
        assert result.exit_code == 0
        assert json.loads(result.stdout) == analyze(path.read_text(), filename=str(path)).to_dict()


def test_learn_teaches_java_and_go_rules_in_indonesian(cli):
    result = cli("analyze", FIXTURES.parent / "go" / "sloppy.go", "--learn", "--lang", "id")
    assert result.exit_code == 0
    assert "CS062" in result.stdout and "Latihan" in result.stdout
# --- codeslop bench on C/C++ programs ------------------------------------------------------------

C_SLOW = (
    "#include <stdio.h>\nint a[100000];\nint main(void){int n; if(scanf(\"%d\",&n)!=1) return 1;\n"
    "for(int i=0;i<n;i++) scanf(\"%d\",&a[i]); int d=0;\n"
    "for(int i=0;i<n;i++){int dup=0; for(int j=0;j<i;j++) if(a[j]==a[i]){dup=1;break;} if(!dup) d++;}\n"
    "printf(\"%d\\n\",d); return 0;}\n"
)
C_FAST = (
    "#include <stdio.h>\nint a[100000]; char seen[100000];\nint main(void){int n; if(scanf(\"%d\",&n)!=1) return 1;\n"
    "for(int i=0;i<n;i++) scanf(\"%d\",&a[i]); int d=0;\n"
    "for(int i=0;i<n;i++) if(!seen[a[i]]){seen[a[i]]=1; d++;}\nprintf(\"%d\\n\",d); return 0;}\n"
)
needs_cc = pytest.mark.skipif(not __import__("shutil").which("cc") and not __import__("shutil").which("gcc"),
                              reason="no C compiler")


@pytest.fixture
def c_versions(tmp_path):
    slow, fast = tmp_path / "slow.c", tmp_path / "fast.c"
    slow.write_text(C_SLOW)
    fast.write_text(C_FAST)
    return slow, fast


@needs_cc
def test_bench_c_program_against_faster_version(cli, c_versions):
    slow, fast = c_versions
    result = cli("bench", slow, "--against", fast, "--sizes", "100,1000,5000", "--runs", "2")
    assert result.exit_code == 0, result.output
    assert "program on stdin" in result.stdout and "same output" in result.stdout
    assert "observed growth · slow.c" in result.stdout


@needs_cc
def test_bench_c_json_and_stdin_files(cli, c_versions, tmp_path):
    slow, _ = c_versions
    data = tmp_path / "case1.txt"
    data.write_text("4\n1 2 2 3\n")
    result = cli("bench", slow, "--stdin", data, "--runs", "1", "--format", "json")
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["language"] == "c" and payload["original"]["results"][0]["output"]["input"] == "case1.txt"


@needs_cc
def test_bench_c_input_errors(cli, c_versions, tmp_path):
    slow, _ = c_versions
    assert cli("bench", slow, "-F", "main").exit_code == 2
    assert cli("bench", slow, "--sizes", "10", "--stdin", slow).exit_code == 2
    assert cli("bench", slow, "--opt", "7").exit_code == 2
    other = tmp_path / "other.py"
    other.write_text("def f(x):\n    return x\n")
    assert cli("bench", slow, "--against", other).exit_code == 2
    assert cli("bench", other, "--runs", "3", "-F", "f").exit_code == 2
    assert cli("bench", other).exit_code == 2  # Python needs --function


# --- analyze --html, --record / history, --watch -----------------------------------------------


def test_html_report_is_self_contained_and_escaped(cli, tmp_path):
    page = tmp_path / "report.html"
    result = cli("analyze", SLOPPY, CLEAN, "--html", page, "--title", "Tugas <1>", "--lang", "id")
    assert result.exit_code == 0 and "HTML report written" in result.stdout
    html = page.read_text()
    assert html.startswith("<!DOCTYPE html>") and "<script" not in html and "http" not in html.split("<body>")[0]
    assert "Tugas &lt;1&gt;" in html and "Laporan" not in html  # custom title wins
    assert "Skor rata-rata" in html  # Indonesian labels
    expected = analyze(SLOPPY.read_text(), filename=str(SLOPPY))
    for rule_id in {f.rule_id for f in expected.findings}:
        assert rule_id in html
    assert f"{expected.score.overall:.1f}" in html


def test_html_includes_history_trend(cli, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    code = tmp_path / "a.py"
    code.write_text(SLOPPY.read_text())
    assert cli("analyze", code, "--record").exit_code == 0
    code.write_text(CLEAN.read_text())
    assert cli("analyze", code, "--record", "--html", "r.html", "--lang", "en").exit_code == 0
    assert "Score history" in (tmp_path / "r.html").read_text()


def test_title_needs_html_and_tag_needs_record(cli):
    assert cli("analyze", CLEAN, "--title", "x").exit_code == 2
    assert cli("analyze", CLEAN, "--tag", "x").exit_code == 2


def test_record_and_history(cli, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    code = tmp_path / "tugas.py"
    code.write_text(SLOPPY.read_text())
    first = cli("analyze", code, "--record", "--tag", "tugas-1")
    assert first.exit_code == 0 and "recorded tugas.py" in first.stdout
    assert "unchanged since the last record" in cli("analyze", code, "--record", "--tag", "tugas-1").stdout
    code.write_text(CLEAN.read_text())
    assert "(was" in cli("analyze", code, "--record", "--tag", "tugas-1").stdout
    table = cli("history")
    assert table.exit_code == 0 and "tugas.py" in table.stdout and "+" in table.stdout
    detail = cli("history", code)
    assert "tugas-1" in detail.stdout and "high/med/low" in detail.stdout
    data = json.loads(cli("history", "--format", "json", "--tag", "tugas-1").stdout)
    assert data["files"][0]["runs"] == 2 and data["files"][0]["last"] == 100.0
    assert "No score history" in cli("history", "--tag", "none").stdout


def test_record_with_json_output_keeps_stdout_clean(cli, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = cli("analyze", CLEAN, "--record", "--format", "json")
    json.loads(result.stdout)
    assert (tmp_path / ".codeslop" / "history.jsonl").exists()


def test_watch_rejects_incompatible_options(cli):
    assert cli("analyze", "-", "--watch", input="x = 1\n").exit_code == 2
    assert cli("analyze", CLEAN, "--watch", "--format", "json").exit_code == 2
    assert cli("analyze", CLEAN, "--watch", "--fix").exit_code == 2
    assert cli("analyze", Path("missing.py"), "--watch").exit_code == 2


def test_watch_runs_until_stopped(cli, tmp_path, monkeypatch):
    from codeslop_cli import watch as watching

    code = tmp_path / "a.py"
    code.write_text(SLOPPY.read_text())
    real = watching.watch

    def two_rounds(paths, on_change, on_error, **kwargs):
        state = {"n": 0}

        def sleep(_):
            state["n"] += 1
            if state["n"] == 2:  # after the first report (1 is the settle wait)
                code.write_text(CLEAN.read_text())

        real(paths, on_change, on_error, interval=0, max_cycles=4, sleep=sleep)

    monkeypatch.setattr(watching, "watch", two_rounds)
    result = cli("analyze", code, "--watch", "--html", tmp_path / "live.html")
    assert result.exit_code == 0, result.output
    assert result.stdout.count("codeslop watch") == 2
    assert "→ 100.0" in result.stdout and (tmp_path / "live.html").exists()
