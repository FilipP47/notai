"""Committing to the notes root.

subprocess rather than a git library. Five commands need no object model, and
a repo holding API keys is a place to add dependencies sparingly (NFR-27).

Two rules hold everywhere here. Every call is git -C <root>, so the process
working directory never decides what gets written and FR-47 holds by
construction. And staging is always by explicit pathspec, never git add -A,
so a hand-edited note left dirty stays dirty instead of being swept into an
unrelated commit (FR-49).

Commits run after the write, never before. A git failure costs you a commit,
never a note (FR-52, NFR-4).
"""

import subprocess
from pathlib import Path

GITIGNORE = ".proposals/\n"

# FR-51. What git leaves behind mid-operation, and what to call it. Order
# matters only for the message, since these do not co-occur in practice.
_IN_PROGRESS = (
    ("MERGE_HEAD", "merge"),
    ("rebase-merge", "rebase"),
    ("rebase-apply", "rebase"),
    ("CHERRY_PICK_HEAD", "cherry-pick"),
    ("REVERT_HEAD", "revert"),
)


class GitError(Exception):
    """A git command failed. The message carries git's own stderr."""


def git(root: Path, *args: str) -> str:
    """Run one git command against the notes root."""
    try:
        done = subprocess.run(
            ["git", "-C", str(root), *args],
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as err:
        detail = (err.stderr or err.stdout or "").strip()
        raise GitError(f"git {' '.join(args)} failed: {detail}") from err
    return done.stdout


def is_repo(root: Path) -> bool:
    """Whether root is a repo in its own right.

    Not whether it is inside one. The notes root lives inside the project
    repo's working tree, so --is-inside-work-tree answers about the project
    repo and every caller here would then address the wrong repository.
    Gitignoring the directory does not change that: ignoring decides what is
    tracked, not what is inside the worktree.
    """
    try:
        toplevel = git(root, "rev-parse", "--show-toplevel").strip()
    except GitError:
        return False
    return Path(toplevel).resolve() == root.resolve()


def git_dir(root: Path) -> Path:
    """Where git keeps its state. Not always <root>/.git."""
    return (root / git(root, "rev-parse", "--git-dir").strip()).resolve()


def in_progress(root: Path) -> str | None:
    """FR-51: name the operation the repo is in the middle of, if any.

    The tool will not try to repair the situation. It names it and exits, and
    you fix it with git.
    """
    state = git_dir(root)
    for marker, name in _IN_PROGRESS:
        if (state / marker).exists():
            return name
    return None


def ensure_repo(root: Path) -> None:
    """FR-48: give the notes root a repo if it has not got one.

    The branch is pinned to main rather than inherited from the machine's
    init.defaultBranch, so the branch name is a fact you can rely on later.
    """
    if is_repo(root):
        return

    git(root, "init", "-b", "main")
    ignore = root / ".gitignore"
    if not ignore.exists():
        ignore.write_text(GITIGNORE, encoding="ascii")
    stage(root, ignore)
    commit(root, "chore: initialise the notes repo")


def tracked(root: Path, path: Path) -> bool:
    """Whether git already knows this path.

    Nothing in the tool commits a draft, so inbox/ is usually untracked and
    an accepted add has no deletion to stage. Staging one anyway is a fatal
    pathspec error, which would turn a saved note into a failed run.
    """
    return bool(git(root, "ls-files", "--", str(path)).strip())


def stage(root: Path, *paths: Path) -> None:
    """FR-49: stage exactly these paths and nothing else.

    --all lets a deletion be staged, which is how an accepted draft leaves
    inbox/ in the same commit as the note it became.
    """
    if paths:
        git(root, "add", "--all", "--", *(str(path) for path in paths))


def commit(root: Path, message: str) -> None:
    """Commit what is staged. Never runs before the write it records."""
    git(root, "commit", "-m", message)
