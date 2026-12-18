"""Unit tests for Doom CLI tools."""

from pathlib import Path

from doom.tools import edit_file, read_file, search, write_file


def test_write_read_edit_search(tmp_path: Path) -> None:
    res = write_file(tmp_path, "hello.py", "print('hello')\n")
    assert res.ok

    res = read_file(tmp_path, "hello.py")
    assert res.ok
    assert "1: print('hello')" in res.output

    res = edit_file(tmp_path, "hello.py", "hello", "doom")
    assert res.ok

    res = search(tmp_path, "doom")
    assert res.ok
    assert "hello.py:1:" in res.output


def test_workspace_boundary(tmp_path: Path) -> None:
    res = read_file(tmp_path, "../outside.txt")
    assert not res.ok
    assert "escapes workspace" in res.output
