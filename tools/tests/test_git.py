"""Git: init on first use, what a commit stages, and a failing git call.

subprocess rather than a git library: five commands need no object model, and
no new dependency sits near the API keys.
"""

import pytest

from notes.git import (
    GitError,
    commit,
    ensure_repo,
    git,
    git_dir,
    in_progress,
    is_repo,
    stage,
)


def test_a_root_that_is_not_a_repo_gets_one(notes_root):
    """FR-48: git init -b main, and a committed .gitignore holding
    .proposals/, before the first write."""
    assert not is_repo(notes_root)
    ensure_repo(notes_root)

    assert is_repo(notes_root)
    assert git(notes_root, "rev-parse", "--abbrev-ref", "HEAD").strip() == "main"
    assert ".proposals/" in (notes_root / ".gitignore").read_text()
    assert git(notes_root, "log", "--oneline").strip()


def test_initialising_commits_only_the_gitignore(notes_root):
    """FR-48 with FR-49: init writes one file and commits that one file. A
    vocabulary already sitting in the root is the author's to commit, and the
    tool never stages a path it did not write."""
    (notes_root / "problems" / "two-sum.md").write_text("mine\n", encoding="ascii")
    ensure_repo(notes_root)

    tracked = git(notes_root, "ls-files").split()
    assert tracked == [".gitignore"]
    untracked = git(notes_root, "status", "--porcelain", "--untracked-files=all")
    assert "problems/two-sum.md" in untracked


def test_the_branch_is_main_whatever_the_machine_says(notes_root, isolated_git):
    """FR-48: pinned rather than inherited, so the branch name is a fact you
    can rely on when adding a remote by hand."""
    isolated_git.write_text("[init]\n\tdefaultBranch = trunk\n", encoding="ascii")
    ensure_repo(notes_root)

    assert git(notes_root, "rev-parse", "--abbrev-ref", "HEAD").strip() == "main"


def test_a_notes_root_inside_another_repo_gets_its_own(nested_root):
    """FR-48: the real layout. The notes root sits inside the project repo's
    working tree, so asking whether the root is inside a repo answers about
    the wrong one. Being gitignored does not help: ignoring a path decides
    whether it is tracked, not whether it is inside the worktree.
    """
    assert not is_repo(nested_root)
    ensure_repo(nested_root)

    assert (nested_root / ".git").is_dir()
    assert git_dir(nested_root) == (nested_root / ".git").resolve()
    assert git(nested_root, "rev-parse", "--abbrev-ref", "HEAD").strip() == "main"


def test_a_nested_root_commits_into_its_own_repo(nested_root):
    """FR-48 with NFR-28: the notes are committed to the notes repo, and the
    surrounding repo is left exactly as it was."""
    outer = nested_root.parent
    before = git(outer, "rev-parse", "HEAD").strip()
    ensure_repo(nested_root)

    assert git(nested_root, "ls-files").split() == [".gitignore"]
    assert git(outer, "rev-parse", "HEAD").strip() == before
    assert git(outer, "status", "--porcelain").strip() == ""


def test_an_existing_repo_is_left_alone(notes_root):
    """FR-48 initialises only when the root is not yet a repo."""
    ensure_repo(notes_root)
    first = git(notes_root, "rev-parse", "HEAD").strip()
    ensure_repo(notes_root)

    assert git(notes_root, "rev-parse", "HEAD").strip() == first


def test_nothing_is_in_progress_in_a_clean_repo(notes_root):
    """FR-51: the common case is that there is nothing to refuse."""
    ensure_repo(notes_root)
    assert in_progress(notes_root) is None


@pytest.mark.parametrize(
    "marker,expected",
    [
        ("MERGE_HEAD", "merge"),
        ("CHERRY_PICK_HEAD", "cherry-pick"),
        ("REVERT_HEAD", "revert"),
    ],
)
def test_an_operation_in_progress_is_detected(notes_root, marker, expected):
    """FR-51: a root mid-merge, mid-rebase, or mid-cherry-pick is refused."""
    ensure_repo(notes_root)
    (notes_root / ".git" / marker).write_text("deadbeef\n", encoding="ascii")

    assert in_progress(notes_root) == expected


@pytest.mark.parametrize("directory", ["rebase-merge", "rebase-apply"])
def test_a_rebase_in_progress_is_detected(notes_root, directory):
    """FR-51: git records a rebase as a directory, not a file."""
    ensure_repo(notes_root)
    (notes_root / ".git" / directory).mkdir()

    assert in_progress(notes_root) == "rebase"


def test_a_real_merge_conflict_is_detected(notes_root):
    """FR-51, against git itself rather than a marker file we wrote."""
    ensure_repo(notes_root)
    target = notes_root / "problems" / "two-sum.md"

    target.write_text("base\n", encoding="ascii")
    stage(notes_root, target)
    commit(notes_root, "base")
    git(notes_root, "checkout", "-b", "other")
    target.write_text("theirs\n", encoding="ascii")
    stage(notes_root, target)
    commit(notes_root, "theirs")
    git(notes_root, "checkout", "main")
    target.write_text("ours\n", encoding="ascii")
    stage(notes_root, target)
    commit(notes_root, "ours")

    with pytest.raises(GitError):
        git(notes_root, "merge", "other")

    assert in_progress(notes_root) == "merge"


def test_a_failing_git_command_reports_its_stderr(notes_root):
    """FR-52: a failing git command exits non-zero and reports git's stderr."""
    ensure_repo(notes_root)
    with pytest.raises(GitError) as caught:
        git(notes_root, "checkout", "no-such-branch")

    assert "no-such-branch" in str(caught.value)


def test_staging_takes_only_the_paths_it_is_given(notes_root):
    """FR-49: a command stages exactly the paths that run wrote. No other path
    is ever staged, which is what stops a half-finished hand edit from being
    swept into an unrelated commit."""
    ensure_repo(notes_root)
    wanted = notes_root / "problems" / "two-sum.md"
    unrelated = notes_root / "problems" / "lru-cache.md"
    wanted.write_text("mine\n", encoding="ascii")
    unrelated.write_text("do not touch\n", encoding="ascii")

    stage(notes_root, wanted)
    staged = git(notes_root, "diff", "--cached", "--name-only").split()

    assert staged == ["problems/two-sum.md"]


def test_a_commit_leaves_unstaged_work_alone(notes_root):
    """FR-49: an unrelated dirty file is still dirty afterwards."""
    ensure_repo(notes_root)
    wanted = notes_root / "problems" / "two-sum.md"
    unrelated = notes_root / "problems" / "lru-cache.md"
    wanted.write_text("mine\n", encoding="ascii")
    unrelated.write_text("do not touch\n", encoding="ascii")

    stage(notes_root, wanted)
    commit(notes_root, "add: two-sum")

    assert "lru-cache.md" in git(notes_root, "status", "--porcelain")
    assert unrelated.read_text() == "do not touch\n"


def test_git_is_always_given_the_root(notes_root, tmp_path, monkeypatch):
    """FR-47: every call is git -C <root>, so the process working directory
    never decides what gets written."""
    ensure_repo(notes_root)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    assert git(notes_root, "rev-parse", "--abbrev-ref", "HEAD").strip() == "main"
