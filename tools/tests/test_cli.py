"""The command line surface for the offline commands."""

import time_machine
from typer.testing import CliRunner

from notes.cli import app

runner = CliRunner()


def run(*args, env=None):
    return runner.invoke(app, list(args), env=env or {})


def test_index_writes_readme_under_the_notes_root(notes_root, write_note):
    """FR-26: notes index regenerates the notes root README.md."""
    write_note("two-sum")
    result = run("index", "--notes-dir", str(notes_root))

    assert result.exit_code == 0
    assert (notes_root / "README.md").exists()


def test_index_is_idempotent(notes_root, write_note):
    """NFR-2: notes index run twice on unchanged input produces a
    byte-identical file."""
    write_note("two-sum")
    run("index", "--notes-dir", str(notes_root))
    first = (notes_root / "README.md").read_bytes()
    run("index", "--notes-dir", str(notes_root))

    assert (notes_root / "README.md").read_bytes() == first


def test_a_missing_notes_root_exits_non_zero_naming_the_path(tmp_path):
    """FR-46: a missing notes root exits non-zero naming the resolved path,
    before any other work."""
    missing = tmp_path / "nowhere"
    result = run("index", "--notes-dir", str(missing))

    assert result.exit_code != 0
    assert str(missing) in result.output


def test_a_notes_root_that_is_a_file_exits_non_zero(tmp_path):
    """FR-46: or one that is not a directory."""
    a_file = tmp_path / "notes"
    a_file.write_text("not a directory", encoding="ascii")
    result = run("index", "--notes-dir", str(a_file))

    assert result.exit_code != 0
    assert str(a_file) in result.output


def test_the_flag_beats_the_environment(notes_root, write_note, tmp_path):
    """FR-45: --notes-dir beats $NOTES_DIR."""
    write_note("two-sum")
    result = run(
        "index", "--notes-dir", str(notes_root), env={"NOTES_DIR": str(tmp_path / "nope")}
    )

    assert result.exit_code == 0
    assert (notes_root / "README.md").exists()


def test_the_environment_is_used_when_the_flag_is_absent(notes_root, write_note):
    """FR-45: else $NOTES_DIR."""
    write_note("two-sum")
    result = run("index", env={"NOTES_DIR": str(notes_root)})

    assert result.exit_code == 0
    assert (notes_root / "README.md").exists()


def test_the_default_is_notes_under_the_working_directory(
    notes_root, write_note, monkeypatch
):
    """FR-45: else ./notes."""
    write_note("two-sum")
    monkeypatch.chdir(notes_root.parent)
    result = run("index")

    assert result.exit_code == 0
    assert (notes_root / "README.md").exists()


def test_review_prints_the_due_list(notes_root, write_note, write_session):
    """FR-62: notes review prints DUE and COMING UP."""
    write_note("two-sum")
    write_session("two-sum", "2026-01-01", felt=5)

    with time_machine.travel("2026-03-01", tick=False):
        result = run("review", "--notes-dir", str(notes_root))

    assert result.exit_code == 0
    assert "DUE" in result.output
    assert "two-sum" in result.output


def test_review_all_removes_the_cap(notes_root, write_note, write_session):
    """FR-67: --all removes the cap."""
    for n in range(14):
        write_note(f"problem-{n:02d}")
        write_session(f"problem-{n:02d}", "2026-01-01", felt=5)

    with time_machine.travel("2026-03-01", tick=False):
        capped = run("review", "--notes-dir", str(notes_root))
        every = run("review", "--notes-dir", str(notes_root), "--all")

    assert "4 more" in capped.output
    assert "more" not in every.output


def test_review_does_not_write_anything(notes_root, write_note, write_session):
    """NFR-1: review reads the clock, but it is still a read-only command."""
    write_note("two-sum")
    write_session("two-sum", "2026-01-01", felt=5)
    before = sorted(p.name for p in notes_root.iterdir())

    with time_machine.travel("2026-03-01", tick=False):
        run("review", "--notes-dir", str(notes_root))

    assert sorted(p.name for p in notes_root.iterdir()) == before
