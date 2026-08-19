"""Turning a draft into a filled schema.

The prompt lives in a file (NFR-24), because the optimisation phase is mostly
prompt iteration and a prompt buried in a string literal is painful to diff.

The retry loop is the guardrail. Vocabulary violations, related entries that
name no file, and unknown paths in inferred are all validation errors, so one
loop handles every one of them the same way: feed the error back and ask
again, three times, then give up without writing anything (FR-42).
"""

import re
from pathlib import Path

import frontmatter as fm
import yaml
from jinja2 import Environment, FileSystemLoader
from pydantic import ValidationError

from notes.backend import Backend
from notes.render import INFERRED_SUFFIX, dump_frontmatter
from notes.schema import build_extraction, first_error
from notes.vocab import load_tags

ATTEMPTS = 3  # FR-42

PROMPTS = Path(__file__).parent / "prompts"
EXAMPLES = PROMPTS / "examples"

# Kept out of the worked examples. These are the author's to state and the
# tool's to copy across; showing them here would teach the model to produce
# fields its schema does not have (FR-16, NFR-8).
PERSONAL_KEYS = ("felt", "solved_on", "time_spent_min")
FIRST_MODEL_SECTION = "My solution"

_HEADING = re.compile(r"^##[ \t]+(.*?)[ \t]*$", re.MULTILINE)


class ExtractionFailed(Exception):
    """Every attempt produced something that would not validate."""


def problem_stems(notes_root: Path) -> list[str]:
    """FR-19: the filenames the model may choose related entries from."""
    return sorted(path.stem for path in (notes_root / "problems").glob("*.md"))


def extraction_model_for(notes_root: Path) -> type:
    """The schema the backend fills, bound to this run's notes root."""
    return build_extraction(
        load_tags(notes_root / "taxonomy" / "tags.yml"),
        related=problem_stems(notes_root),
    )


def _worked_example(path: Path) -> str:
    """One golden note, reduced to the part the model is responsible for."""
    post = fm.loads(path.read_text(encoding="ascii"))
    metadata = {k: v for k, v in post.metadata.items() if k not in PERSONAL_KEYS}

    body = post.content
    for heading in _HEADING.finditer(post.content):
        if heading.group(1).removesuffix(INFERRED_SUFFIX) == FIRST_MODEL_SECTION:
            body = post.content[heading.start() :]
            break

    return f"---\n{dump_frontmatter(metadata)}---\n\n{body.strip()}\n"


def build_prompt(notes_root: Path, draft_body: str) -> str:
    """The prompt for one draft.

    draft_body is the draft with its personal header already removed by
    draft.py, so the personal facts are never in here (FR-16).
    """
    vocabulary = yaml.safe_load(
        (notes_root / "taxonomy" / "tags.yml").read_text(encoding="utf-8")
    )["tags"]

    env = Environment(
        loader=FileSystemLoader(PROMPTS), trim_blocks=True, lstrip_blocks=True
    )
    return env.get_template("extract.md").render(
        tags=sorted(vocabulary),
        problems=problem_stems(notes_root),
        examples=usable_examples(set(vocabulary)),
        draft=draft_body.strip(),
    )


def usable_examples(vocabulary: set[str]) -> list[str]:
    """The worked examples this vocabulary can support.

    The examples ship with the tool; the vocabulary belongs to the author. An
    example tagged with a word the author has removed would sit in the same
    prompt as the list it is not on, teaching the exact mistake FR-12 exists
    to prevent. Better to show one example than a contradiction.
    """
    usable = []
    for path in sorted(EXAMPLES.glob("*.md")):
        tags = set(fm.loads(path.read_text(encoding="ascii")).get("tags") or [])
        if tags <= vocabulary:
            usable.append(_worked_example(path))
    return usable


def extract(
    backend: Backend, notes_root: Path, draft_body: str, attempts: int = ATTEMPTS
):
    """Ask the backend to fill the schema, retrying on validation failure.

    Only validation failures are retried. A provider outage is not something a
    second attempt fixes, so it is raised as it is rather than making the
    author wait three times over.
    """
    schema = extraction_model_for(notes_root)
    prompt = build_prompt(notes_root, draft_body)

    context = ""
    last = "no attempt was made"
    for _ in range(attempts):
        try:
            return backend.extract(prompt, schema, context)
        except ValidationError as err:
            last = first_error(err)
            context = (
                f"Your previous attempt was rejected: {last}."
                " Return the whole result again, corrected. Choose only from"
                " the tag vocabulary and the list of existing notes above."
            )

    raise ExtractionFailed(f"extraction failed after {attempts} attempts: {last}")
