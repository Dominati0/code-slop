"""--watch: analyse at start, then only what was saved; new and deleted files are noticed."""

from codeslop_cli import watch


def test_watch_reports_initial_then_only_changed_files(tmp_path):
    a, b = tmp_path / "a.py", tmp_path / "b.py"
    a.write_text("x = 1\n")
    b.write_text("y = 2\n")
    calls = []
    edits = iter([lambda: a.write_text("x = 10\n"), lambda: (tmp_path / "c.py").write_text("z = 3\n"),
                  lambda: b.unlink(), lambda: None, lambda: None, lambda: None, lambda: None])
    polls = {"n": 0}

    def fake_sleep(_seconds):
        polls["n"] += 1
        if polls["n"] % 2 == 0:  # every other sleep is the main interval: make the next edit
            next(edits, lambda: None)()

    def on_change(updated, removed, all_files):
        calls.append(({p.name for p in updated}, {p.name for p in removed}))

    watch.watch([tmp_path], on_change, lambda m: None, interval=0, max_cycles=8, sleep=fake_sleep)
    assert calls[0] == ({"a.py", "b.py"}, set())
    assert ({"a.py"}, set()) in calls
    assert ({"c.py"}, set()) in calls
    assert (set(), {"b.py"}) in calls


def test_watch_reports_missing_files_once(tmp_path):
    errors = []
    watch.watch([tmp_path], lambda *a: None, errors.append, interval=0, max_cycles=3, sleep=lambda s: None)
    assert errors == ["no supported source files found in the given paths"]
