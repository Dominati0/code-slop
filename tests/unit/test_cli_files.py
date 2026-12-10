import pytest
from codeslop_cli.files import InputError, collect_files


def test_directory_walk_skips_virtualenvs_and_hidden_dirs(tmp_path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "a.py").write_text("x = 1\n")
    (tmp_path / "pkg" / "notes.txt").write_text("hi\n")
    for skipped in (".venv", "node_modules", ".hidden"):
        (tmp_path / skipped).mkdir()
        (tmp_path / skipped / "b.py").write_text("x = 1\n")
    assert collect_files([tmp_path]) == [tmp_path / "pkg" / "a.py"]


def test_duplicates_are_removed(tmp_path):
    f = tmp_path / "a.py"
    f.write_text("x = 1\n")
    assert collect_files([f, f, tmp_path]) == [f]


def test_empty_directory_is_an_error(tmp_path):
    with pytest.raises(InputError, match="no supported source files"):
        collect_files([tmp_path])


def test_directory_walk_includes_js_ts_and_skips_generated_files(tmp_path):
    for name in ("app.js", "types.ts", "view.tsx", "bundle.min.js", "types.d.ts", "README.md"):
        (tmp_path / name).write_text("export {};\n")
    assert [p.name for p in collect_files([tmp_path])] == ["app.js", "types.ts", "view.tsx"]


def test_explicit_declaration_file_is_still_analysed(tmp_path):
    f = tmp_path / "types.d.ts"
    f.write_text("export declare function f(): void;\n")
    assert collect_files([f]) == [f]
