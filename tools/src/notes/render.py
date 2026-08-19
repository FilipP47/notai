"""Model to markdown.

The template ships with the tool rather than sitting in the notes repo,
because it has to agree with schema.py for the FR-39 round-trip to hold. A
template that drifts out of sync with the schema is a note format with two
writers and no reader.
"""

import datetime as dt
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader

# Field name, and the heading it is rendered under (FR-8). Order is render
# order, and it is fixed: NFR-2 wants the same model to produce the same bytes.
SECTIONS = (
    ("what_was_hard", "What was hard"),
    ("my_solution", "My solution"),
    ("optimal_approach", "Optimal approach"),
)

# FR-18. Parsing strips this again, and parse.py imports it from here so the
# two can never disagree about the exact string.
INFERRED_SUFFIX = " (inferred)"

# FR-3, in render order.
FRONTMATTER_FIELDS = (
    "title",
    "url",
    "difficulty",
    "felt",
    "tags",
    "related",
    "solved_on",
    "time_spent_min",
    "complexity",
    "inferred",
)

_TEMPLATES = Path(__file__).parent / "templates"


class _Dumper(yaml.SafeDumper):
    """Writes null as an empty value, and indents sequences under their key.

    Both are readability choices: a note is a file the author reads, not just
    a file the tool parses.
    """

    def increase_indent(self, flow: bool = False, indentless: bool = False) -> None:
        return super().increase_indent(flow, False)


def _empty_null(dumper: yaml.SafeDumper, _value: None) -> yaml.Node:
    """FR-20: a null field renders as empty, never as None or null."""
    return dumper.represent_scalar("tag:yaml.org,2002:null", "")


_Dumper.add_representer(type(None), _empty_null)


def _complexity(pair) -> dict | None:
    if pair is None:
        return None
    out = {}
    for side in ("mine", "optimal"):
        value = getattr(pair, side)
        out[side] = None if value is None else {"time": value.time, "space": value.space}
    return out if any(out.values()) else None


def _blank_if_empty(values: list) -> list | None:
    """An empty list reads better as a blank value. The schema turns it back
    into an empty list on the way in, so the round trip is unaffected."""
    return list(values) or None


def _frontmatter(note) -> dict:
    """The ten fields of FR-3, in a fixed order, as plain YAML-able values."""
    return {
        "title": note.title,
        "url": note.url,
        "difficulty": None if note.difficulty is None else note.difficulty.value,
        "felt": note.felt,
        "tags": [tag.value for tag in note.tags],
        "related": _blank_if_empty(note.related),
        "solved_on": note.solved_on,
        "time_spent_min": note.time_spent_min,
        "complexity": _complexity(note.complexity),
        "inferred": _blank_if_empty(note.inferred),
    }


def _sections(note) -> list[dict]:
    inferred = set(note.inferred)
    return [
        {
            "heading": heading,
            "suffix": INFERRED_SUFFIX if f"body.{field}" in inferred else "",
            "content": getattr(note.body, field),
        }
        for field, heading in SECTIONS
    ]


def dump_frontmatter(data: dict) -> str:
    """YAML for a frontmatter block: fixed order, nulls as blanks."""
    return yaml.dump(
        data,
        Dumper=_Dumper,
        sort_keys=False,
        allow_unicode=False,
        default_flow_style=False,
        width=1000,
    )


def render_note(note) -> str:
    """Render a note model to the markdown that lands in problems/."""
    data = _frontmatter(note)
    assert tuple(data) == FRONTMATTER_FIELDS, "frontmatter order must be fixed"

    frontmatter = dump_frontmatter(data)

    env = Environment(
        loader=FileSystemLoader(_TEMPLATES),
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )
    return env.get_template("problem.md.j2").render(
        frontmatter=frontmatter, sections=_sections(note)
    )
