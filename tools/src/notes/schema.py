"""The note schema.

Defined once, here, and the only source of truth for the note format (NFR-23).

Two models, not one. Note is the full note as rendered. Extraction is the
subset the backend is asked to fill, and it has no personal field in it at all
(FR-16). That omission is the whole of NFR-8: the model cannot fabricate a felt
rating or a solve date because it is never asked for one. Deterministic code
fills those from the draft instead (FR-40, FR-41).

Both models take their tags type from the vocabulary at runtime, so the two
build_* factories at the bottom are how you get a usable class.
"""

import datetime as dt
import enum
from collections.abc import Sequence
from typing import Annotated

from pydantic import BaseModel, Field, ValidationError, create_model, field_validator

# Paths the model may claim to have inferred (FR-15). Objective and derived
# facts only. Authored paths (title, complexity.mine, body.my_solution) are in
# the schema because the model reads them out of the draft, but claiming to
# have inferred one is a bug rather than a disclosure. Personal paths are not
# in the extraction schema at all.
INFERABLE_PATHS = frozenset(
    {
        "difficulty",
        "url",
        "tags",
        "related",
        "complexity.optimal",
        "body.optimal_approach",
    }
)


class Difficulty(str, enum.Enum):
    easy = "easy"
    medium = "medium"
    hard = "hard"


class Complexity(BaseModel):
    """Big-O cost of one solution."""

    time: str | None = None
    space: str | None = None


class ComplexityPair(BaseModel):
    """The author's own cost against the best known cost."""

    mine: Complexity | None = None
    optimal: Complexity | None = None


class Body(BaseModel):
    """The three body sections of a note (FR-8)."""

    what_was_hard: str | None = None
    my_solution: str | None = None
    optimal_approach: str | None = None


# Deliberately not related to Body by inheritance, and deliberately repeating
# the two field declarations. Inheriting from Body and then excluding the
# personal section would leave it in model_fields and so in the JSON schema the
# backend is handed, which is the one thing NFR-8 forbids. Inheriting the other
# way would make a Body substitutable wherever this model is expected. Two
# plain models cost two lines and make the guarantee structural.
#
# Nothing in this class may name a personal field, not even in a docstring:
# pydantic copies docstrings into the JSON schema as descriptions, so a
# docstring is prompt text the backend reads.
class ExtractionBody(BaseModel):
    """The prose sections of the write-up."""

    my_solution: str | None = None
    optimal_approach: str | None = None


class _Shared(BaseModel):
    """A LeetCode problem write-up."""

    title: str
    url: str | None = None
    difficulty: Difficulty | None = None
    tags: list[str]
    related: list[str] = []
    complexity: ComplexityPair | None = None
    inferred: list[str] = []

    @field_validator("related", "inferred", mode="before")
    @classmethod
    def _null_becomes_empty(cls, value: object) -> object:
        """FR-4: a list field may be null. It means the same as empty."""
        return [] if value is None else value

    @field_validator("inferred")
    @classmethod
    def _only_inferable_paths(cls, value: list[str]) -> list[str]:
        """FR-15: any other string in inferred fails validation."""
        unknown = sorted({p for p in value if p not in INFERABLE_PATHS})
        if unknown:
            raise ValueError(
                "not an inferable path: "
                + ", ".join(unknown)
                + ". Inferable paths are: "
                + ", ".join(sorted(INFERABLE_PATHS))
            )
        return value


class NoteBase(_Shared):
    """A full note, personal fields included (FR-3)."""

    felt: Annotated[int, Field(ge=1, le=5)] | None = None
    solved_on: dt.date | None = None
    time_spent_min: Annotated[int, Field(ge=0)] | None = None
    body: Body = Body()


# The note schema minus every personal field (FR-16, NFR-8). See the note on
# ExtractionBody: the docstring below is read by the backend.
class ExtractionBase(_Shared):
    """A LeetCode problem write-up."""

    body: ExtractionBody = ExtractionBody()


def build_note(tags: type[enum.Enum]) -> type[NoteBase]:
    """The note model, with the runtime vocabulary as its tags type."""
    return create_model("Note", __base__=NoteBase, tags=(list[tags], ...))


def _related_type(stems: Sequence[str]):
    """FR-19: related entries come from the filenames that exist in problems/.

    Built as an enum for the same reason the vocabulary is: it reaches the JSON
    schema, so the backend is handed the legal values rather than being asked
    to remember them, and an illegal one is a validation error the retry loop
    already knows how to handle.
    """
    if not stems:
        # Nothing to link to yet. An empty list is the only legal value.
        return Annotated[list[str], Field(max_length=0)]
    choice = enum.Enum("RelatedNote", {stem: stem for stem in sorted(stems)}, type=str)
    return list[choice]


def build_extraction(
    tags: type[enum.Enum], related: Sequence[str] | None = None
) -> type[ExtractionBase]:
    """The extraction model, bound to this run's vocabulary and note list.

    related defaults to unconstrained, which is what the schema tests want.
    The pipeline always passes the real filenames.
    """
    fields = {"tags": (list[tags], ...)}
    if related is not None:
        fields["related"] = (_related_type(related), [])
    return create_model("Extraction", __base__=ExtractionBase, **fields)


def first_error(err: ValidationError) -> str:
    """One readable line out of a ValidationError.

    Pydantic's own rendering carries a type code and a documentation URL,
    which is noise in a lint report the author reads dozens of times.
    """
    first = err.errors()[0]
    where = ".".join(str(part) for part in first["loc"])
    message = first["msg"].removeprefix("Value error, ")

    # Name the value that was rejected, which pydantic's message often omits.
    # ascii() rather than repr(), so a value carrying a curly quote cannot put
    # a non-ASCII character into lint's own output (NFR-11, FR-32).
    got = first.get("input")
    if isinstance(got, (str, int, float, bool)) and str(got) not in message:
        message = f"{message}, got {ascii(got)}"

    return f"{where}: {message}" if where else message
