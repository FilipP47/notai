"""notes session: recording that you came back to a problem."""

import time_machine
from typer.testing import CliRunner

from notes.cli import app
from notes.git import git

runner = CliRunner()
TODAY = "2026-03-01"

PRACTICE = """\
---
problem: two-sum
reviewed_on: 2026-03-01
kind: practice
felt: 2
time_spent_min: 12
---
"""


def run(*args, root=None):
    args = [*args, "--notes-dir", str(root)] if root else list(args)
    with time_machine.travel(TODAY, tick=False):
        return runner.invoke(app, args)


def test_a_session_run_writes_regenerates_and_commits(
    repo, write_note, stub_editor
):
    """FR-57: notes session opens $EDITOR on a pre-filled template, validates,
    writes, regenerates the index, and commits."""
    write_note("two-sum")
    stub_editor(PRACTICE)

    result = run("session", "two-sum", root=repo)

    assert result.exit_code == 0, result.output
    assert (repo / "sessions" / "two-sum" / f"{TODAY}.md").exists()
    assert (repo / "README.md").exists()

    # The two paths this run wrote are committed. Everything else the author
    # happens to have lying around is left exactly as it was (FR-49).
    tracked = git(repo, "ls-files").split()
    assert f"sessions/two-sum/{TODAY}.md" in tracked
    assert "README.md" in tracked


def test_the_commit_message_names_the_stem_and_date(repo, write_note, stub_editor):
    """FR-65: the commit message is session: <stem> <date>."""
    write_note("two-sum")
    stub_editor(PRACTICE)
    run("session", "two-sum", root=repo)

    assert git(repo, "log", "-1", "--pretty=%s").strip() == f"session: two-sum {TODAY}"


def test_a_session_commit_stages_the_session_and_the_index_only(
    repo, write_note, stub_editor
):
    """FR-49: a command stages exactly the paths that run wrote."""
    write_note("two-sum")
    stub_editor(PRACTICE)
    run("session", "two-sum", root=repo)

    changed = git(repo, "show", "--name-only", "--pretty=", "HEAD").split()
    assert sorted(changed) == ["README.md", f"sessions/two-sum/{TODAY}.md"]


def test_an_unrelated_dirty_note_is_still_dirty(repo, write_note, stub_editor):
    """FR-49: editing a note goes through $EDITOR rather than the CLI, so the
    tool never observes an edit and must not guess at one. git add -A would
    bury a half-finished hand edit inside an unrelated commit."""
    write_note("two-sum")
    write_note("lru-cache")
    git(repo, "add", "--all")
    git(repo, "commit", "-m", "seed")
    (repo / "problems" / "lru-cache.md").write_text("half-finished\n", encoding="ascii")

    stub_editor(PRACTICE)
    run("session", "two-sum", root=repo)

    assert "problems/lru-cache.md" in git(repo, "status", "--porcelain")
    assert (repo / "problems" / "lru-cache.md").read_text() == "half-finished\n"


def test_an_unknown_stem_is_refused_without_opening_the_editor(
    repo, write_note, stub_editor
):
    """FR-59: a stem with no note in problems/ is refused before the editor
    opens."""
    marker = stub_editor(PRACTICE)
    result = run("session", "no-such-problem", root=repo)

    assert result.exit_code != 0
    assert "no-such-problem" in result.output
    assert not marker.exists()


def test_a_second_session_on_the_same_date_is_refused(
    repo, write_note, write_session, stub_editor
):
    """FR-58: one session per problem per day, refused naming the path."""
    write_note("two-sum")
    existing = write_session("two-sum", TODAY, felt=3)
    marker = stub_editor(PRACTICE)

    result = run("session", "two-sum", root=repo)

    assert result.exit_code != 0
    assert str(existing) in result.output
    assert not marker.exists()


def test_an_unchanged_buffer_writes_nothing_and_exits_zero(
    repo, write_note, stub_editor
):
    """FR-57: an editor buffer left unchanged aborts the run, writes nothing,
    and exits 0. Deciding not to record a session is not a failure."""
    write_note("two-sum")
    stub_editor(None)

    result = run("session", "two-sum", root=repo)

    assert result.exit_code == 0
    assert not (repo / "sessions" / "two-sum").exists()
    assert git(repo, "log", "--oneline").count("\n") == 1


def test_an_empty_buffer_writes_nothing_and_exits_zero(repo, write_note, stub_editor):
    """FR-57: or left empty."""
    write_note("two-sum")
    stub_editor("")

    result = run("session", "two-sum", root=repo)

    assert result.exit_code == 0
    assert not (repo / "sessions" / "two-sum").exists()


def test_invalid_frontmatter_keeps_what_was_typed(repo, write_note, stub_editor):
    """FR-60, NFR-4: a session failing validation is not written, and the error
    names a temp path holding what the author typed. The rule is never lose
    what the author wrote, and editor text is exactly that."""
    typed = PRACTICE.replace("felt: 2", "felt: 9") + "\nsome hard-won prose\n"
    write_note("two-sum")
    stub_editor(typed)

    result = run("session", "two-sum", root=repo)

    assert result.exit_code != 0
    assert not (repo / "sessions" / "two-sum" / f"{TODAY}.md").exists()

    kept = [line for line in result.output.split() if line.endswith(".md")]
    assert kept, f"no temp path named in: {result.output}"
    from pathlib import Path

    assert "some hard-won prose" in Path(kept[-1]).read_text()


def test_defer_opens_no_editor_and_writes_a_defer_session(
    repo, write_note, stub_editor
):
    """FR-66: skipping has to cost one line of typing or it will not get used,
    and an unused skip means an abandoned tool."""
    write_note("two-sum")
    marker = stub_editor(PRACTICE)

    result = run("session", "two-sum", "--defer", root=repo)

    assert result.exit_code == 0
    assert not marker.exists()
    written = (repo / "sessions" / "two-sum" / f"{TODAY}.md").read_text()
    assert "kind: defer" in written
    assert "defer_days: 7" in written


def test_defer_with_a_number_records_that_number(repo, write_note, stub_editor):
    """FR-66: --defer 30 writes defer_days: 30. A duration you named, not a
    policy you selected."""
    write_note("two-sum")
    stub_editor(PRACTICE)

    run("session", "two-sum", "--defer", "30", root=repo)

    assert "defer_days: 30" in (repo / "sessions" / "two-sum" / f"{TODAY}.md").read_text()


def test_retire_opens_no_editor_and_writes_a_retire_session(
    repo, write_note, stub_editor
):
    """FR-66: --retire takes a problem off the list for good."""
    write_note("two-sum")
    marker = stub_editor(PRACTICE)

    result = run("session", "two-sum", "--retire", root=repo)

    assert result.exit_code == 0
    assert not marker.exists()
    assert "kind: retire" in (repo / "sessions" / "two-sum" / f"{TODAY}.md").read_text()


def test_defer_and_retire_together_are_refused(repo, write_note, stub_editor):
    """FR-66: the two flags are mutually exclusive."""
    write_note("two-sum")
    stub_editor(PRACTICE)

    result = run("session", "two-sum", "--defer", "--retire", root=repo)

    assert result.exit_code != 0
    assert not (repo / "sessions" / "two-sum").exists()


def test_a_rebase_in_progress_is_refused_before_any_write(
    repo, write_note, stub_editor
):
    """FR-51: a notes root mid-rebase exits non-zero before any write. The
    tool names the situation and exits; you fix it with git."""
    write_note("two-sum")
    (repo / ".git" / "rebase-merge").mkdir()
    marker = stub_editor(PRACTICE)

    result = run("session", "two-sum", "--defer", root=repo)

    assert result.exit_code != 0
    assert "rebase" in result.output
    assert not marker.exists()
    assert not (repo / "sessions" / "two-sum").exists()


def test_a_failing_commit_leaves_the_session_on_disk(repo, write_note, stub_editor):
    """FR-52, NFR-4: a failing git command exits non-zero and reports git's
    stderr. Files already written stay on disk. Git is subordinate to never
    losing what the author wrote: a git failure costs you a commit, never a
    session."""
    write_note("two-sum")
    hook = repo / ".git" / "hooks" / "pre-commit"
    hook.parent.mkdir(parents=True, exist_ok=True)
    hook.write_text("#!/bin/sh\nexit 1\n", encoding="ascii")
    hook.chmod(0o755)
    stub_editor(PRACTICE)

    result = run("session", "two-sum", root=repo)

    assert result.exit_code != 0
    assert (repo / "sessions" / "two-sum" / f"{TODAY}.md").exists()


def test_a_session_is_refused_when_the_note_is_missing_even_with_defer(
    repo, stub_editor
):
    """FR-59 applies to every path into the command, not just the editor one."""
    result = run("session", "ghost", "--defer", root=repo)

    assert result.exit_code != 0
    assert "ghost" in result.output


def test_a_later_practice_session_is_validated_against_its_predecessor(
    repo, write_note, write_session, stub_editor
):
    """FR-69: a practice session with a predecessor requires approach, and the
    command has to enforce it at write time rather than leaving it to lint."""
    write_note("two-sum")
    write_session("two-sum", "2026-01-01", felt=3)
    stub_editor(PRACTICE)

    result = run("session", "two-sum", root=repo)

    assert result.exit_code != 0
    assert "approach" in result.output
    assert not (repo / "sessions" / "two-sum" / f"{TODAY}.md").exists()
