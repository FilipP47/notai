"""Shared fixtures. Every test builds its own vocabulary under tmp_path, so no
test depends on the vocabulary the author happens to be curating."""

from pathlib import Path

import pytest
import yaml

from notes.root import DEFAULT as ANCHORED_DEFAULT  # captured before the guard

# A small stand-in vocabulary. Real tags.yml has ~40; this is enough to prove
# the loading rules while keeping failure output readable. It covers every tag
# the two shipped worked examples use, so a prompt built against it can show
# both of them.
SAMPLE_TAGS = [
    "array",
    "hashing",
    "two-pointers",
    "graph",
    "dynamic-programming",
    "topological-sort",
    "dfs",
]


def _write_tags(path: Path, tags: list[str]) -> Path:
    path.write_text(yaml.safe_dump({"tags": list(tags)}), encoding="ascii")
    return path


@pytest.fixture(autouse=True)
def no_ambient_notes_root(tmp_path, monkeypatch):
    """No test may resolve to the author's real notes (NFR-19, FR-47).

    The default is anchored to this checkout, so a command run without
    --notes-dir would otherwise write into the notes being curated.
    """
    monkeypatch.setattr("notes.root.DEFAULT", tmp_path / "unset-notes-root")


@pytest.fixture
def anchored_default() -> Path:
    """The real FR-45 default, captured at import before the guard above
    replaces it. Only the tests that assert the anchor itself need it."""
    return ANCHORED_DEFAULT


@pytest.fixture(autouse=True)
def isolated_git(tmp_path: Path, monkeypatch) -> Path:
    """Git runs against an empty config with an identity supplied by the
    environment, so the suite neither reads the machine's git config nor needs
    one to exist (NFR-19). Returns the global config file, for the test that
    needs init.defaultBranch set to something other than main."""
    config = tmp_path / "gitconfig"
    config.write_text("", encoding="ascii")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", "/dev/null")
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "NotAI Test")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "test@example.invalid")
    return config


@pytest.fixture
def write_tags():
    """Write a tags.yml. A fixture rather than an import, so no test needs
    conftest on sys.path."""
    return _write_tags


@pytest.fixture
def sample_tags() -> list[str]:
    """The stand-in vocabulary, for tests that assert against its contents."""
    return list(SAMPLE_TAGS)


@pytest.fixture
def tags_file(tmp_path: Path) -> Path:
    return _write_tags(tmp_path / "tags.yml", SAMPLE_TAGS)


@pytest.fixture
def tags(tags_file: Path):
    from notes.vocab import load_tags

    return load_tags(tags_file)


@pytest.fixture
def note_model(tags):
    from notes.schema import build_note

    return build_note(tags)


@pytest.fixture
def extraction_model(tags):
    from notes.schema import build_extraction

    return build_extraction(tags)


@pytest.fixture
def minimal_note() -> dict:
    """The least a note may carry: FR-4 makes everything else nullable."""
    return {"title": "Two Sum", "tags": ["array", "hashing"]}


@pytest.fixture
def full_note() -> dict:
    """Every field populated, including one inferred body section, so a render
    has something to put in every slot."""
    return {
        "title": "Two Sum",
        "url": "https://leetcode.com/problems/two-sum/",
        "difficulty": "easy",
        "felt": 3,
        "tags": ["array", "hashing"],
        "related": ["three-sum"],
        "solved_on": "2026-08-09",
        "time_spent_min": 40,
        "complexity": {
            "mine": {"time": "O(n log n)", "space": "O(n)"},
            "optimal": {"time": "O(n)", "space": "O(1)"},
        },
        "inferred": ["difficulty", "complexity.optimal", "body.optimal_approach"],
        "body": {
            "what_was_hard": "kept trying to sort before realising I needed\nthe original indices.",
            "my_solution": "One pass hash map. Check for the complement before\ninserting, which handles the [3, 3] case.",
            "optimal_approach": "One pass with a hash map is already optimal.",
        },
    }


@pytest.fixture
def notes_root(tmp_path: Path) -> Path:
    """A notes root laid out the way Phase 0 leaves it, minus the git repo."""
    root = tmp_path / "notes"
    for name in ("inbox", "problems", "sessions", "taxonomy"):
        (root / name).mkdir(parents=True)
    _write_tags(root / "taxonomy" / "tags.yml", SAMPLE_TAGS)
    (root / "taxonomy" / "review.yml").write_text(
        yaml.safe_dump({"intervals": {1: 60, 2: 30, 3: 14, 4: 7, 5: 3}, "defer_days": 7}),
        encoding="ascii",
    )
    return root


@pytest.fixture
def nested_root(tmp_path: Path) -> Path:
    """A notes root inside another repo's working tree, gitignored by it.

    This is the layout the tool actually runs in, and the one no other
    fixture reproduces: notes_root sits under tmp_path, outside any repo.
    """
    from notes.git import git

    outer = tmp_path / "project"
    root = outer / "notes"
    for name in ("inbox", "problems", "sessions", "taxonomy"):
        (root / name).mkdir(parents=True)
    _write_tags(root / "taxonomy" / "tags.yml", SAMPLE_TAGS)

    git(outer, "init", "-b", "main")
    (outer / ".gitignore").write_text("/notes/\n", encoding="ascii")
    git(outer, "add", ".gitignore")
    git(outer, "commit", "-m", "outer repo")
    return root


@pytest.fixture
def write_note(notes_root: Path):
    """Put a note in problems/, built through the real schema and renderer so
    a fixture can never be a shape the tool would not itself write."""

    def _write(stem: str, **fields) -> Path:
        from notes.render import render_note
        from notes.schema import build_note
        from notes.vocab import load_tags

        model = build_note(load_tags(notes_root / "taxonomy" / "tags.yml"))
        defaults = {
            "title": stem.replace("-", " ").title(),
            "url": f"https://leetcode.com/problems/{stem}/",
            "difficulty": "medium",
            "felt": 3,
            "tags": ["array"],
            "solved_on": "2026-01-01",
            "time_spent_min": 30,
            "complexity": {"mine": {"time": "O(n)", "space": "O(n)"}},
            "body": {
                "what_was_hard": "the indices.",
                "my_solution": "a hash map.",
                "optimal_approach": "the same hash map.",
            },
        }
        path = notes_root / "problems" / f"{stem}.md"
        path.write_text(render_note(model(**{**defaults, **fields})), encoding="ascii")
        return path

    return _write


@pytest.fixture
def write_session(notes_root: Path):
    """Put a session in sessions/<stem>/<date>.md."""

    def _write(stem: str, date: str, body: str = "", **fields) -> Path:
        folder = notes_root / "sessions" / (fields.pop("folder", None) or stem)
        folder.mkdir(parents=True, exist_ok=True)
        data = {
            "problem": fields.pop("problem", stem),
            "reviewed_on": fields.pop("reviewed_on", date),
            "kind": fields.pop("kind", "practice"),
        }
        if data["kind"] == "practice":
            data.setdefault("felt", fields.pop("felt", 3))
        data.update(fields)
        path = folder / f"{date}.md"
        text = "---\n" + yaml.safe_dump(data, sort_keys=False) + "---\n"
        if body:
            text += "\n" + body.strip() + "\n"
        path.write_text(text, encoding="ascii")
        return path

    return _write


@pytest.fixture
def stub_editor(tmp_path: Path, monkeypatch):
    """Stub $EDITOR with a script that writes a fixed buffer. The suite never
    launches a real editor.

    The script also touches a marker file, so a test can prove the editor was
    never invoked at all (FR-59).
    """
    marker = tmp_path / "editor-ran"

    def _stub(content: str | None = None) -> Path:
        script = tmp_path / "stub-editor.sh"
        if content is None:  # leave the buffer exactly as it was found
            body = f'touch "{marker}"\n'
        else:
            payload = tmp_path / "payload.md"
            payload.write_text(content, encoding="ascii")
            body = f'touch "{marker}"\ncat "{payload}" > "$1"\n'
        script.write_text(f"#!/bin/sh\n{body}", encoding="ascii")
        script.chmod(0o755)
        monkeypatch.setenv("EDITOR", str(script))
        return marker

    return _stub


@pytest.fixture
def repo(notes_root: Path) -> Path:
    """A notes root that is already a git repo, as every command leaves it."""
    from notes.git import ensure_repo

    ensure_repo(notes_root)
    return notes_root
