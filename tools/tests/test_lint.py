"""notes lint: validation across the whole notes root.

The offending characters are written as escapes rather than literals, so this
file stays typable and so a reader can tell an em dash from an en dash.

Every failure mode is detected and reported, notes and sessions alike, and
every one is reported rather than only the first.
"""

from typer.testing import CliRunner

from notes.cli import app
from notes.lint import lint

runner = CliRunner()


def run(root, *args):
    return runner.invoke(app, ["lint", "--notes-dir", str(root), *args])


def test_a_clean_repo_exits_zero(notes_root, write_note, write_session):
    """FR-34: notes lint exits non-zero on any failure, and zero otherwise."""
    write_note("two-sum", solved_on="2026-01-01", felt=3)
    write_session("two-sum", "2026-01-01", felt=3)

    result = run(notes_root)
    assert result.exit_code == 0, result.output


def test_an_empty_notes_root_is_clean(notes_root):
    """A fresh notes root has nothing to complain about."""
    assert run(notes_root).exit_code == 0


def test_a_schema_invalid_note_is_reported_by_name(notes_root, write_note):
    """FR-31, FR-34: notes lint validates every note against the schema and
    names the file."""
    path = write_note("two-sum")
    path.write_text(path.read_text().replace("felt: 3", "felt: 9"), encoding="ascii")

    result = run(notes_root)
    assert result.exit_code != 0
    assert "problems/two-sum.md" in result.output


def test_a_note_with_a_tag_outside_the_vocabulary_is_reported(notes_root, write_note):
    """FR-31: one drift and the tag index silently splits in two."""
    path = write_note("two-sum")
    path.write_text(path.read_text().replace("- array", "- arrays"), encoding="ascii")

    result = run(notes_root)
    assert result.exit_code != 0
    assert "arrays" in result.output


def test_an_em_dash_is_reported_with_file_line_and_column(notes_root, write_note):
    """FR-32: notes lint fails on any non-ASCII byte, reporting file, line,
    column, and the offending codepoint in escaped form."""
    path = write_note("two-sum")
    text = path.read_text()
    lines = text.splitlines(keepends=True)
    hit = next(i for i, line in enumerate(lines) if line.startswith("## My solution"))
    lines[hit + 2] = "a hash map \u2014 one pass.\n"
    path.write_text("".join(lines), encoding="utf-8")

    result = run(notes_root)
    assert result.exit_code != 0
    assert "U+2014" in result.output
    assert "em dash" in result.output.lower()
    assert f"problems/two-sum.md:{hit + 3}:12" in result.output


def test_a_curly_quote_is_reported(notes_root, write_note):
    """FR-32: not just dashes."""
    path = write_note("two-sum")
    path.write_text(path.read_text() + "\nthe \u201cclever\u201d bit.\n", encoding="utf-8")

    result = run(notes_root)
    assert result.exit_code != 0
    assert "U+201C" in result.output


def test_the_lint_output_is_itself_ascii(notes_root, write_note):
    """FR-32, NFR-11: lint output is generated text, so it reports the escape
    and never the character. Printing an em dash to complain about an em dash
    is a lint that cannot lint itself."""
    path = write_note("two-sum")
    path.write_text(path.read_text() + "\nan em dash \u2014 here.\n", encoding="utf-8")

    result = run(notes_root)
    result.output.encode("ascii")
    assert "\u2014" not in result.output


def test_a_non_ascii_readme_is_reported(notes_root, write_note):
    """FR-32: the check covers problems/ and README.md."""
    write_note("two-sum")
    (notes_root / "README.md").write_text("caf\u00e9\n", encoding="utf-8")

    result = run(notes_root)
    assert result.exit_code != 0
    assert "README.md" in result.output


def test_a_related_entry_with_no_matching_file_is_reported(notes_root, write_note):
    """FR-33: dead links that look like real cross-references."""
    write_note("two-sum", related=["three-sum"])

    result = run(notes_root)
    assert result.exit_code != 0
    assert "three-sum" in result.output


def test_a_related_entry_that_resolves_is_accepted(notes_root, write_note):
    """FR-33: and a real one is fine."""
    write_note("two-sum", related=["three-sum"])
    write_note("three-sum")

    assert run(notes_root).exit_code == 0


def test_three_broken_files_produce_three_reports(notes_root, write_note):
    """FR-34: prints every problem found, not just the first. Fixing one
    problem per run is how a lint gets abandoned."""
    for stem in ("a-one", "b-two", "c-three"):
        write_note(stem, related=["ghost"])

    result = run(notes_root)
    assert result.exit_code != 0
    for stem in ("a-one", "b-two", "c-three"):
        assert stem in result.output


# --- sessions, FR-63 ----------------------------------------------------------


def test_an_invalid_session_is_reported(notes_root, write_note, write_session):
    """FR-63: notes lint validates every session file."""
    write_note("two-sum")
    path = write_session("two-sum", "2026-01-01", felt=3)
    path.write_text(path.read_text().replace("felt: 3", "felt: 9"), encoding="ascii")

    result = run(notes_root)
    assert result.exit_code != 0
    assert "sessions/two-sum/2026-01-01.md" in result.output


def test_a_session_whose_problem_has_no_note_is_reported(notes_root, write_session):
    """FR-63: a session for a deleted problem."""
    write_session("ghost", "2026-01-01", felt=3)

    result = run(notes_root)
    assert result.exit_code != 0
    assert "ghost" in result.output


def test_a_note_disagreeing_with_its_earliest_session_is_reported(
    notes_root, write_note, write_session
):
    """FR-63: solved_on or felt drifted after a hand edit. This is the cost of
    keeping them in the note, and lint is what stops it rotting."""
    write_note("two-sum", solved_on="2026-01-01", felt=3)
    write_session("two-sum", "2026-01-01", felt=5)

    result = run(notes_root)
    assert result.exit_code != 0
    assert "felt" in result.output


def test_a_note_disagreeing_on_the_date_is_reported(
    notes_root, write_note, write_session
):
    """FR-63: the same for solved_on."""
    write_note("two-sum", solved_on="2026-02-02", felt=3)
    write_session("two-sum", "2026-01-01", felt=3)

    result = run(notes_root)
    assert result.exit_code != 0
    assert "solved_on" in result.output


def test_a_note_with_no_session_is_not_reported_for_disagreement(
    notes_root, write_note
):
    """FR-63: skipped when a note has no session, since there is nothing to
    disagree with."""
    write_note("two-sum", solved_on="2026-01-01", felt=3)

    assert run(notes_root).exit_code == 0


def test_a_note_whose_earliest_session_is_a_defer_is_not_compared(
    notes_root, write_note, write_session
):
    """FR-63: a defer carries no rating, so there is nothing to compare the
    note's felt against."""
    write_note("two-sum", solved_on="2026-01-01", felt=3)
    write_session("two-sum", "2025-12-01", kind="defer", defer_days=7)

    assert run(notes_root).exit_code == 0


def test_findings_are_sorted(notes_root, write_note):
    """NFR-3: ordering in generated output is stable. A lint that reorders its
    own output makes a diff impossible to read."""
    for stem in ("c-three", "a-one", "b-two"):
        write_note(stem, related=["ghost"])

    first = run(notes_root).output
    assert first == run(notes_root).output
    assert first.index("a-one") < first.index("b-two") < first.index("c-three")


def test_lint_writes_nothing(notes_root, write_note, write_session):
    """Lint is a read-only command."""
    write_note("two-sum", solved_on="2026-01-01", felt=3)
    write_session("two-sum", "2026-01-01", felt=3)
    before = {p: p.stat().st_mtime_ns for p in notes_root.rglob("*") if p.is_file()}

    run(notes_root)

    assert {p: p.stat().st_mtime_ns for p in notes_root.rglob("*") if p.is_file()} == before


def test_lint_returns_findings_as_data(notes_root, write_note):
    """The CLI prints; the module returns. Everything else in the tool can ask
    what is wrong without parsing stdout."""
    write_note("two-sum", related=["ghost"])

    findings = lint(notes_root)
    assert len(findings) == 1
    assert findings[0].path.name == "two-sum.md"
