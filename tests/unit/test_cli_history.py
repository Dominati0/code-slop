"""Score history: record per file and tag, skip unchanged runs, summarise the trend."""

from datetime import UTC, datetime

import pytest
from codeslop_cli import history
from codeslop_engine import analyze

SLOPPY = "def f(flag):\n    if flag == True:\n        return True\n    else:\n        return False\n"
CLEAN = "def f(flag):\n    return bool(flag)\n"


def _report(tmp_path, text, name="a.py"):
    path = tmp_path / name
    path.write_text(text)
    return analyze(text, filename=str(path)), text


def test_record_appends_and_skips_unchanged(tmp_path):
    store = tmp_path / ".codeslop" / "history.jsonl"
    first = history.record(*map(list, zip(_report(tmp_path, SLOPPY), strict=True)), store, "tugas-1")
    assert len(first.added) == 1 and first.added[0]["file"] == "a.py" and first.added[0]["tag"] == "tugas-1"
    again = history.record(*map(list, zip(_report(tmp_path, SLOPPY), strict=True)), store, "tugas-1")
    assert again.added == [] and again.unchanged == ["a.py"]
    better = history.record(*map(list, zip(_report(tmp_path, CLEAN), strict=True)), store, "tugas-1")
    assert better.previous["a.py"] == first.added[0]["score"]
    runs = history.select(history.load(store))["a.py"]
    assert [r["score"] for r in runs] == [first.added[0]["score"], better.added[0]["score"]]
    assert history.summary(runs)["change"] > 0


def test_tags_are_separate_and_filterable(tmp_path):
    store = tmp_path / "h.jsonl"
    history.record(*map(list, zip(_report(tmp_path, SLOPPY), strict=True)), store, "t1")
    history.record(*map(list, zip(_report(tmp_path, SLOPPY), strict=True)), store, "t2")  # other tag: added
    assert len(history.load(store)) == 2
    assert len(history.select(history.load(store), tag="t2")["a.py"]) == 1


def test_syntax_errors_and_stdin_are_not_recorded(tmp_path):
    broken = analyze("def (:\n", filename=str(tmp_path / "b.py"))
    stdin = analyze(CLEAN)
    result = history.record([broken, stdin], ["def (:\n", CLEAN], tmp_path / "h.jsonl")
    assert result.added == [] and not (tmp_path / "h.jsonl").exists()


def test_paths_are_relative_to_the_project(tmp_path):
    store = tmp_path / ".codeslop" / "history.jsonl"
    (tmp_path / "src").mkdir()
    report, text = _report(tmp_path, CLEAN, "src/x.py")
    entry = history.entry_for(report, text, store, None, datetime(2026, 1, 1, tzinfo=UTC))
    assert entry["file"] == "src/x.py" and entry["time"] == "2026-01-01T00:00:00+00:00"


def test_select_by_folder_prefix_and_sparkline(tmp_path):
    entries = [{"file": "src/a.py", "score": 10, "time": "2"}, {"file": "src/a.py", "score": 90, "time": "1"},
               {"file": "other.py", "score": 50, "time": "1"}]
    grouped = history.select(entries, ["src"])
    assert list(grouped) == ["src/a.py"] and [r["score"] for r in grouped["src/a.py"]] == [90, 10]
    assert history.sparkline([0, 50, 100]) == "▁▅█"


def test_bad_history_file(tmp_path):
    bad = tmp_path / "h.jsonl"
    bad.write_text("not json\n")
    with pytest.raises(history.HistoryError, match="line 1"):
        history.load(bad)
