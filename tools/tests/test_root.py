"""Resolving the notes root, and refusing a bad one."""

from pathlib import Path

import pytest

from notes.root import NotesRootError, require_notes_root, resolve_notes_root


def test_the_flag_beats_the_environment_beats_the_default(tmp_path, monkeypatch):
    """FR-45: --notes-dir, else $NOTES_DIR, else ./notes."""
    monkeypatch.chdir(tmp_path)
    flag, env = tmp_path / "from-flag", tmp_path / "from-env"

    assert resolve_notes_root(flag, {"NOTES_DIR": str(env)}) == flag.resolve()
    assert resolve_notes_root(None, {"NOTES_DIR": str(env)}) == env.resolve()
    assert resolve_notes_root(None, {}) == (tmp_path / "notes").resolve()


def test_an_empty_environment_variable_is_not_a_notes_root(tmp_path, monkeypatch):
    """FR-45: NOTES_DIR= set to nothing falls through to the default rather
    than resolving to the current directory."""
    monkeypatch.chdir(tmp_path)
    assert resolve_notes_root(None, {"NOTES_DIR": ""}) == (tmp_path / "notes").resolve()


def test_the_resolved_root_is_absolute(tmp_path, monkeypatch):
    """Every git call is made with an absolute -C path, so the process
    working directory can never change what gets written."""
    monkeypatch.chdir(tmp_path)
    assert resolve_notes_root(Path("notes"), {}).is_absolute()


def test_a_missing_root_is_refused_naming_the_resolved_path(tmp_path):
    """FR-46: a notes root that is missing exits non-zero naming the resolved
    path, before any other work."""
    missing = tmp_path / "nowhere"
    with pytest.raises(NotesRootError) as caught:
        require_notes_root(missing, {})
    assert str(missing) in str(caught.value)


def test_a_root_that_is_a_file_is_refused(tmp_path):
    """FR-46: or is not a directory."""
    a_file = tmp_path / "notes"
    a_file.write_text("not a directory", encoding="ascii")
    with pytest.raises(NotesRootError) as caught:
        require_notes_root(a_file, {})
    assert str(a_file) in str(caught.value)


def test_a_real_root_is_returned(notes_root):
    """FR-46: and a directory that exists is simply accepted."""
    assert require_notes_root(notes_root, {}) == notes_root.resolve()
