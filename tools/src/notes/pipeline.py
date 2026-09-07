"""notes add: a draft in inbox/ becomes a note in problems/.

Wiring, almost entirely. Every piece this calls is built and tested on its
own: the draft reader, the retry loop, the renderer, the index, and git. What
lives here is the order they run in, and the two rules that order exists to
keep.

The first is NFR-4. A draft is the only copy of what the author thought, so it
is deleted after its note is on disk and never before. Every failure path
below leaves inbox/ exactly as it was found (NFR-5).

The second is the personal boundary. Extraction happens on the draft body
alone, and the personal facts are merged in afterwards, on data the model
never saw (FR-16, FR-40, FR-41, NFR-8). That merge is _merge, and it is the
only place a personal field is written.
"""

import datetime as dt
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from notes.backend import Backend, InstructorBackend, require_model
from notes.draft import Draft, read_draft
from notes.extract import ExtractionFailed, extract
from notes.git import commit, stage, tracked
from notes.index import write_index
from notes.parse import note_model_for
from notes.record import PROPOSALS, preflight
from notes.render import render_note


class AddError(Exception):
    """The run is refused. The message says why, and names a path when there
    is one to name."""


@dataclass(frozen=True)
class Outcome:
    """What happened, for the CLI to report. A run with no note is not a
    failure: an empty inbox and a rejected proposal both end here."""

    message: str
    note: Path | None = None


def make_backend(root: Path) -> Backend:
    """FR-36: the real backend, built from taxonomy/model.yml.

    A function rather than a constructor call at the call site, so the suite
    can replace the whole LLM seam in one line and run offline (NFR-19).
    """
    return InstructorBackend(require_model(root))


def choose_draft(root: Path, given: Path | None) -> Path | None:
    """FR-14: the named draft, else the alphabetically first in inbox/.

    A name is resolved against inbox/ first, so `notes add two-sum.md` works
    from anywhere. Whatever it resolves to has to sit inside the notes root,
    because a command that read a file elsewhere would break FR-47.
    """
    inbox = root / "inbox"
    if given is None:
        drafts = sorted(path for path in inbox.glob("*.md") if path.is_file())
        return drafts[0] if drafts else None

    candidates = [inbox / given, given] if not given.is_absolute() else [given]
    for candidate in candidates:
        if candidate.is_file():
            path = candidate.resolve()
            if not path.is_relative_to(root):
                raise AddError(f"{path} is outside the notes root at {root}")
            return path
    raise AddError(f"no draft at {given}")


def _merge(extraction, draft: Draft, note_model: type):
    """The personal half of the note, filled from the draft (FR-40, FR-41).

    The extraction schema has no personal field in it, so nothing here can
    overwrite a value the model produced: there is no such value to overwrite.
    """
    data = extraction.model_dump(mode="json")
    data["felt"] = draft.felt
    data["solved_on"] = draft.solved_on
    data["time_spent_min"] = draft.time_spent_min
    data["body"]["what_was_hard"] = draft.what_was_hard
    return note_model(**data)


def _session_one(root: Path, stem: str, draft: Draft) -> Path | None:
    """FR-56: session 1, dated from the draft header, when it carried both
    solved and felt.

    No approach and no body: the note is the write-up of session 1, and there
    is no earlier session to compare it against (FR-69). time_spent_min rides
    along when the header gave it, being the same personal fact.
    """
    if draft.solved_on is None or draft.felt is None:
        return None

    on: dt.date = draft.solved_on
    lines = [
        "---",
        f"problem: {stem}",
        f"reviewed_on: {on.isoformat()}",
        "kind: practice",
        f"felt: {draft.felt}",
    ]
    if draft.time_spent_min is not None:
        lines.append(f"time_spent_min: {draft.time_spent_min}")

    path = root / "sessions" / stem / f"{on.isoformat()}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join([*lines, "---", ""]), encoding="ascii")
    return path


def _accept(root: Path, stem: str, proposal: Path, draft_path: Path, draft: Draft) -> Path:
    """Everything an accept does, in the one order NFR-4 allows.

    The note lands first, by a move rather than a write, so there is no moment
    where the draft is gone and the note is half written (NFR-7). The draft
    goes only once the note is in place, and the commit runs last: a git
    failure costs a commit, never a note (FR-52).
    """
    note_path = root / "problems" / f"{stem}.md"
    proposal.replace(note_path)

    session = _session_one(root, stem, draft)
    committed_draft = tracked(root, draft_path)
    draft_path.unlink()
    index = write_index(root)

    written = [note_path, index]
    written += [path for path in (session, draft_path if committed_draft else None) if path]
    stage(root, *written)  # FR-49: these paths and no others
    commit(root, f"add: {stem}")  # FR-50
    return note_path


def add(
    root: Path,
    given: Path | None = None,
    backend: Backend | None = None,
    confirm: Callable[[str], bool] = lambda _: True,
) -> Outcome:
    """Run one draft through the pipeline. One draft per run."""
    backend = backend or make_backend(root)  # FR-44, before the draft is read
    preflight(root)  # FR-51 then FR-48

    draft_path = choose_draft(root, given)
    if draft_path is None:  # FR-14
        return Outcome(f"nothing in {root / 'inbox'}")

    stem = draft_path.stem
    note_path = root / "problems" / f"{stem}.md"
    if note_path.exists():  # FR-43, before any LLM call
        raise AddError(
            f"a note for {stem} is already at {note_path}."
            " Record a session for it instead, or rename the draft"
        )

    draft = read_draft(draft_path.read_text(encoding="utf-8"))
    try:
        extraction = extract(backend, root, draft.body)
    except ExtractionFailed:
        raise  # already a sentence about attempts, and already retried
    except Exception as err:  # an outage, a bad key, a timeout: not ours to retry
        raise AddError(f"the model call failed: {err}") from err
    note = _merge(extraction, draft, note_model_for(root))

    proposal = root / PROPOSALS / f"{stem}.md"
    proposal.parent.mkdir(parents=True, exist_ok=True)
    proposal.write_text(render_note(note), encoding="ascii")

    if not confirm(proposal.read_text(encoding="ascii")):
        proposal.unlink()  # NFR-5: the draft is untouched
        return Outcome(f"rejected. The draft is still at {draft_path}")

    return Outcome(f"wrote {_accept(root, stem, proposal, draft_path, draft)}", note_path)
