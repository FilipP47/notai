"""Resolving the notes root, and refusing a bad one."""

from pathlib import Path

import pytest

import notes
import notes.root
from notes.root import NotesRootError, require_notes_root, resolve_notes_root


def test_the_flag_beats_the_anchored_default(tmp_path, monkeypatch):
    """FR-45: --notes-dir, else the notes root that sits beside the code."""
    monkeypatch.chdir(tmp_path)
    flag = tmp_path / "from-flag"

    assert resolve_notes_root(flag) == flag.resolve()
    assert resolve_notes_root(None) == notes.root.DEFAULT


def test_the_default_does_not_depend_on_the_working_directory(tmp_path, monkeypatch):
    """FR-45: the whole point of anchoring. The same command run from two
    directories resolves to the same notes root."""
    monkeypatch.chdir(tmp_path)
    from_one = resolve_notes_root(None)
    monkeypatch.chdir(tmp_path.parent)

    assert resolve_notes_root(None) == from_one


def test_the_default_sits_beside_the_code(anchored_default):
    """FR-45: the default is worked out from the package location, so it names
    the notes root in this checkout and never a stray ./notes."""
    beside_the_code = Path(notes.__file__).resolve().parents[3] / "notes"

    assert anchored_default == beside_the_code
    assert anchored_default.is_absolute()


def test_the_environment_cannot_set_the_notes_root(tmp_path, monkeypatch):
    """FR-45: the location is worked out, not configured, so a stale NOTES_DIR
    left in a shell cannot quietly redirect a write."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("NOTES_DIR", str(tmp_path / "from-env"))

    assert resolve_notes_root(None) == notes.root.DEFAULT


def test_the_resolved_root_is_absolute(tmp_path, monkeypatch):
    """Every git call is made with an absolute -C path, so the process
    working directory can never change what gets written."""
    monkeypatch.chdir(tmp_path)
    assert resolve_notes_root(Path("notes")).is_absolute()


def test_a_missing_root_is_refused_naming_the_resolved_path(tmp_path):
    """FR-46: a notes root that is missing exits non-zero naming the resolved
    path, before any other work."""
    missing = tmp_path / "nowhere"
    with pytest.raises(NotesRootError) as caught:
        require_notes_root(missing)
    assert str(missing) in str(caught.value)


def test_a_root_that_is_a_file_is_refused(tmp_path):
    """FR-46: or is not a directory."""
    a_file = tmp_path / "notes"
    a_file.write_text("not a directory", encoding="ascii")
    with pytest.raises(NotesRootError) as caught:
        require_notes_root(a_file)
    assert str(a_file) in str(caught.value)


def test_a_real_root_is_returned(notes_root):
    """FR-46: and a directory that exists is simply accepted."""
    assert require_notes_root(notes_root) == notes_root.resolve()
