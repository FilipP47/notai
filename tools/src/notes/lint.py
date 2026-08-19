"""notes lint: validate the whole notes root.

This is the CI gate. It reports every problem it finds rather than the first,
because fixing one problem per run is how a lint gets abandoned (FR-34).

Findings come back as data and the CLI does the printing, so the rest of the
tool can ask what is wrong without parsing stdout.
"""

import unicodedata
from dataclasses import dataclass
from pathlib import Path

from notes.parse import ParseError, load_note, note_model_for
from notes.session import Kind, SessionError, check_approach_rule, load_session
from notes.vocab import VocabularyError


@dataclass(frozen=True)
class Finding:
    path: Path
    message: str
    line: int | None = None
    column: int | None = None

    def render(self, root: Path) -> str:
        """FR-32's format: path, line, column, then what is wrong."""
        try:
            where = str(self.path.relative_to(root))
        except ValueError:
            where = str(self.path)
        if self.line is not None:
            where += f":{self.line}"
            if self.column is not None:
                where += f":{self.column}"
        return f"{where}: {self.message}"


def _sort_key(finding: Finding) -> tuple:
    return (str(finding.path), finding.line or 0, finding.column or 0, finding.message)


def _ascii_findings(path: Path) -> list[Finding]:
    """FR-32: any non-ASCII byte, reported as an escape.

    The escape and never the character: lint output is generated text, so
    NFR-11 applies to it too, and a lint that cannot lint its own output is
    not a control.
    """
    findings = []
    text = path.read_text(encoding="utf-8", errors="replace")
    for row, line in enumerate(text.splitlines(), start=1):
        for column, character in enumerate(line, start=1):
            if character.isascii():
                continue
            name = unicodedata.name(character, "unnamed codepoint").lower()
            findings.append(
                Finding(
                    path,
                    f"non-ASCII U+{ord(character):04X} ({name})",
                    line=row,
                    column=column,
                )
            )
    return findings


def _note_findings(root: Path) -> tuple[list[Finding], dict]:
    """FR-31 and FR-33: the schema, and related entries that resolve."""
    findings: list[Finding] = []
    notes: dict[str, object] = {}

    try:
        model = note_model_for(root)
    except (VocabularyError, OSError) as err:
        return [Finding(root / "taxonomy" / "tags.yml", str(err))], {}

    paths = sorted((root / "problems").glob("*.md"))
    stems = {path.stem for path in paths}

    for path in paths:
        try:
            notes[path.stem] = load_note(path, model)
        except (ParseError, ValueError) as err:
            findings.append(Finding(path, _tidy(err, path)))
            continue
        for entry in notes[path.stem].related:
            if entry not in stems:  # FR-33
                findings.append(
                    Finding(path, f"related entry {entry} has no file in problems/")
                )
    return findings, notes


def _session_findings(root: Path, notes: dict) -> tuple[list[Finding], dict]:
    """FR-63: the same rules over sessions/, plus the two cross-checks."""
    findings: list[Finding] = []
    by_problem: dict[str, list] = {}

    for path in sorted((root / "sessions").glob("*/*.md")):
        try:
            session = load_session(path)
        except SessionError as err:
            findings.append(Finding(path, _tidy(err, path)))
            continue
        by_problem.setdefault(session.problem, []).append(session)
        if session.problem not in notes:
            findings.append(
                Finding(path, f"no note at problems/{session.problem}.md for this session")
            )

    for problem, sessions in sorted(by_problem.items()):
        sessions.sort(key=lambda s: s.reviewed_on)
        try:
            check_approach_rule(root, problem, sessions)
        except SessionError as err:
            folder = root / "sessions" / problem
            findings.append(Finding(folder, _tidy(err, folder)))

    return findings, by_problem


def _agreement_findings(root: Path, notes: dict, sessions: dict) -> list[Finding]:
    """FR-63: a note with at least one session agrees with its earliest.

    This is the cost of keeping solved_on and felt in the note. The
    duplication buys a note that reads standalone, and this is what stops it
    rotting. Skipped when a note has no session, since there is nothing to
    disagree with.

    The comparison is against the earliest practice session, not simply the
    earliest session. A defer records that you did not solve it, so it carries
    no rating and its date says nothing about when the note was written.
    """
    findings = []
    for stem, note in sorted(notes.items()):
        history = [s for s in sessions.get(stem, []) if s.kind is Kind.practice]
        if not history:
            continue
        earliest = history[0]
        path = root / "problems" / f"{stem}.md"

        if note.solved_on != earliest.reviewed_on:
            findings.append(
                Finding(
                    path,
                    f"solved_on is {note.solved_on} but the earliest practice"
                    f" session is {earliest.reviewed_on}",
                )
            )
        if note.felt != earliest.felt:
            findings.append(
                Finding(
                    path,
                    f"felt is {note.felt} but the earliest practice session"
                    f" recorded {earliest.felt}",
                )
            )
    return findings


def lint(root: Path) -> list[Finding]:
    """Every problem in the notes root, in a stable order (NFR-3)."""
    findings, notes = _note_findings(root)
    session_findings, sessions = _session_findings(root, notes)
    findings += session_findings
    findings += _agreement_findings(root, notes, sessions)

    for path in [*sorted((root / "problems").glob("*.md")), root / "README.md"]:
        if path.exists():
            findings += _ascii_findings(path)

    return sorted(findings, key=_sort_key)


def _tidy(err: Exception, path: Path) -> str:
    """Findings carry their own path, so an error that already names it would
    print it twice."""
    message = str(err).replace("\n", " ").strip()
    return message.removeprefix(f"{path}: ").strip()
