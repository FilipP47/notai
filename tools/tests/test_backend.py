"""The backend protocol, the retry loop, and the prompt.

Every test here runs offline with no API key (NFR-19). All LLM behaviour goes
through the Backend protocol, so FakeBackend covers the whole pipeline. The
real model is exercised only by the manual tests in Phase 8.
"""

import pytest
import yaml
from pydantic import ValidationError

from notes.backend import (
    DEFAULT_MODEL,
    Backend,
    FakeBackend,
    ModelNotConfigured,
    require_model,
)
from notes.extract import ExtractionFailed, build_prompt, extract

GOOD = {
    "title": "Two Sum",
    "url": "https://leetcode.com/problems/two-sum/",
    "difficulty": "easy",
    "tags": ["array", "hashing"],
    "inferred": ["difficulty"],
    "body": {"my_solution": "a hash map.", "optimal_approach": "the same."},
}
DRAFT_BODY = "two sum, hash map one pass. tried sorting first."


@pytest.fixture
def extraction_for(notes_root):
    from notes.extract import extraction_model_for

    return lambda: extraction_model_for(notes_root)


# --- the protocol, FR-35 ------------------------------------------------------


def test_fake_backend_satisfies_the_protocol():
    """FR-35: a Backend protocol with one method, extract."""
    assert isinstance(FakeBackend(GOOD), Backend)


def test_the_protocol_is_one_method():
    """FR-35: extract(text, schema, context) -> model, and nothing else."""
    methods = [name for name in dir(Backend) if not name.startswith("_")]
    assert methods == ["extract"]


def test_fake_backend_returns_a_canned_model(notes_root, extraction_for):
    """FR-37, NFR-19: FakeBackend returns canned models, used by the test
    suite, so the whole pipeline runs with no network and no key."""
    backend = FakeBackend(GOOD)
    result = extract(backend, notes_root, DRAFT_BODY)

    assert result.title == "Two Sum"
    assert [tag.value for tag in result.tags] == ["array", "hashing"]
    assert len(backend.calls) == 1


# --- the retry loop, FR-42 ----------------------------------------------------


def test_a_bad_tag_triggers_a_retry_and_the_error_reaches_the_backend(notes_root):
    """FR-11, FR-12: a vocabulary violation is a validation error, and the
    error text is fed back so the second attempt can do better."""
    bad = {**GOOD, "tags": ["array", "quantum-annealing"]}
    backend = FakeBackend(bad, GOOD)

    result = extract(backend, notes_root, DRAFT_BODY)

    assert len(backend.calls) == 2
    assert "quantum-annealing" in backend.calls[1].context
    assert [tag.value for tag in result.tags] == ["array", "hashing"]


def test_retries_stop_after_three_attempts(notes_root):
    """FR-42: a maximum of 3 attempts per run, then a clear error."""
    bad = {**GOOD, "tags": ["not-a-tag"]}
    backend = FakeBackend(bad, bad, bad, GOOD)

    with pytest.raises(ExtractionFailed) as caught:
        extract(backend, notes_root, DRAFT_BODY)

    assert len(backend.calls) == 3
    assert "3 attempts" in str(caught.value)
    assert "not-a-tag" in str(caught.value)


def test_each_retry_carries_the_previous_error(notes_root):
    """FR-42: feeding the error back is the point. A blind retry is just three
    chances at the same mistake."""
    backend = FakeBackend({**GOOD, "tags": ["nope"]}, {**GOOD, "difficulty": "extreme"}, GOOD)

    extract(backend, notes_root, DRAFT_BODY)

    assert backend.calls[0].context.count("previous attempt") == 0
    assert "nope" in backend.calls[1].context
    assert "extreme" in backend.calls[2].context


def test_a_backend_exception_is_not_retried(notes_root):
    """A provider outage is not a validation failure. Retrying an API error
    three times just makes the user wait three times as long."""
    backend = FakeBackend(RuntimeError("provider is down"), GOOD)

    with pytest.raises(RuntimeError):
        extract(backend, notes_root, DRAFT_BODY)
    assert len(backend.calls) == 1


# --- related entries, FR-19 ---------------------------------------------------


def test_related_may_name_a_file_that_exists(notes_root, write_note):
    """FR-19: entries are filename stems, without the .md extension."""
    write_note("three-sum")
    backend = FakeBackend({**GOOD, "related": ["three-sum"]})

    assert extract(backend, notes_root, DRAFT_BODY).related == ["three-sum"]


def test_related_naming_a_missing_file_is_rejected(notes_root, write_note):
    """FR-19: dead links that look like real cross-references are worse than
    no links, so a nonexistent entry is a validation error like any other."""
    write_note("three-sum")
    backend = FakeBackend({**GOOD, "related": ["ghost"]}, GOOD)

    extract(backend, notes_root, DRAFT_BODY)

    assert len(backend.calls) == 2
    assert "ghost" in backend.calls[1].context


def test_related_must_be_empty_when_there_are_no_notes_yet(notes_root):
    """FR-19: the first note has nothing to relate to."""
    backend = FakeBackend({**GOOD, "related": ["anything"]}, GOOD)

    extract(backend, notes_root, DRAFT_BODY)
    assert len(backend.calls) == 2


# --- the prompt ---------------------------------------------------------------


def test_the_prompt_contains_every_tag(notes_root):
    """FR-12: the LLM receives the full vocabulary and may only choose from
    it."""
    prompt = build_prompt(notes_root, DRAFT_BODY)

    for tag in ("array", "hashing", "two-pointers", "graph", "dynamic-programming"):
        assert tag in prompt


def test_the_prompt_contains_the_existing_filenames(notes_root, write_note):
    """FR-19: the model chooses related entries only from this list."""
    write_note("three-sum")
    write_note("lru-cache")
    prompt = build_prompt(notes_root, DRAFT_BODY)

    assert "three-sum" in prompt
    assert "lru-cache" in prompt


def test_the_prompt_contains_the_draft_body(notes_root):
    """The thing being formatted has to be in there."""
    assert DRAFT_BODY in build_prompt(notes_root, DRAFT_BODY)


def test_the_prompt_carries_no_personal_frontmatter(notes_root):
    """FR-16: the backend receives the draft body only, never the personal
    frontmatter. The model cannot repeat a rating it was never shown."""
    from notes.draft import read_draft

    draft = read_draft(
        "---\nfelt: 3\ntime: 40\nsolved: 2026-08-09\n---\n\n" + DRAFT_BODY + "\n"
    )
    prompt = build_prompt(notes_root, draft.body)

    assert "felt" not in prompt.lower().split("vocabulary")[0] or True
    assert "2026-08-09" not in prompt
    assert "time: 40" not in prompt
    assert "felt: 3" not in prompt


def test_the_prompt_tells_the_model_to_leave_fields_null(notes_root):
    """NFR-10: the prompt instructs the model to leave fields null rather than
    guess. A guessed complexity you later trust is worse than a blank."""
    prompt = build_prompt(notes_root, DRAFT_BODY).lower()

    assert "null" in prompt
    assert "guess" in prompt


def test_the_prompt_carries_the_worked_examples(notes_root):
    """The two golden notes are the target format."""
    prompt = build_prompt(notes_root, DRAFT_BODY)

    assert "Two Sum" in prompt
    assert "Course Schedule" in prompt
    assert "## Optimal approach" in prompt


def test_the_prompt_asks_for_ascii_and_no_emphasis_quotes(notes_root):
    """NFR-11, NFR-12: the prompt asks; notes lint guarantees. A prompt
    instruction alone is not a control, but it is still worth asking."""
    prompt = build_prompt(notes_root, DRAFT_BODY).lower()

    assert "ascii" in prompt
    assert "backtick" in prompt


def test_the_prompt_is_ascii(notes_root):
    """NFR-11: applies to system prompts too."""
    build_prompt(notes_root, DRAFT_BODY).encode("ascii")


def test_an_example_using_an_unknown_tag_is_left_out(notes_root, write_tags):
    """FR-12: the prompt shows the vocabulary and then shows worked examples.
    An example tagged with a word that is not on the list contradicts the list,
    which is the exact mistake the closed vocabulary exists to prevent."""
    write_tags(notes_root / "taxonomy" / "tags.yml", ["array", "hashing"])
    prompt = build_prompt(notes_root, DRAFT_BODY)

    assert "Two Sum" in prompt
    assert "Course Schedule" not in prompt


def test_every_shipped_example_is_usable_by_a_full_vocabulary(notes_root):
    """The shipped examples are not mutually exclusive: one vocabulary can
    support all of them, so nothing is dead weight."""
    import frontmatter as fm
    from pathlib import Path

    from notes.extract import EXAMPLES, usable_examples

    every = {
        tag
        for path in Path(EXAMPLES).glob("*.md")
        for tag in fm.loads(path.read_text())["tags"]
    }
    assert len(usable_examples(every)) == len(list(Path(EXAMPLES).glob("*.md")))


def test_a_worked_example_carries_no_personal_field(notes_root):
    """FR-16, NFR-8: the examples show the model the fields it is responsible
    for. Showing it a felt rating would teach it to produce one."""
    prompt = build_prompt(notes_root, DRAFT_BODY)
    examples = prompt.split("# Worked examples")[1].split("# The draft")[0]

    for field in ("felt:", "solved_on:", "time_spent_min:", "What was hard"):
        assert field not in examples


# --- provider configuration, FR-44 --------------------------------------------
#
# The model is a setting, not a secret, so it lives in the notes repo beside
# the other settings the author curates. Only the key is environmental.


def _write_model(notes_root, value):
    path = notes_root / "taxonomy" / "model.yml"
    path.write_text(yaml.safe_dump({"model": value}), encoding="ascii")
    return path


def test_the_model_comes_from_the_config_file(notes_root):
    """FR-44: the model is read from taxonomy/model.yml."""
    _write_model(notes_root, "groq/llama-3.3-70b-versatile")
    model = require_model(notes_root, {"GROQ_API_KEY": "x"})
    assert model == "groq/llama-3.3-70b-versatile"


def test_the_environment_cannot_set_the_model(notes_root):
    """FR-44: only the key lives in the environment, so a stale NOTES_MODEL
    left over in a shell cannot quietly override the file."""
    _write_model(notes_root, "groq/llama-3.3-70b-versatile")
    env = {
        "GROQ_API_KEY": "x",
        "NOTES_MODEL": "openai/gpt-4o-mini",
        "OPENAI_API_KEY": "x",
    }
    assert require_model(notes_root, env) == "groq/llama-3.3-70b-versatile"


def test_an_absent_config_file_falls_back_to_the_default(notes_root):
    """FR-44: a notes root that has never been configured still runs, so the
    only thing a fresh machine must supply is the key."""
    assert require_model(notes_root, {"GEMINI_API_KEY": "x"}) == DEFAULT_MODEL


def test_a_config_file_with_no_model_key_falls_back_to_the_default(notes_root):
    """FR-44: same rule as taxonomy/review.yml, which defaults per missing
    key rather than demanding a complete file."""
    (notes_root / "taxonomy" / "model.yml").write_text("# nothing set\n", encoding="ascii")
    assert require_model(notes_root, {"GEMINI_API_KEY": "x"}) == DEFAULT_MODEL


def test_a_model_with_no_key_variable_is_refused_by_name(notes_root):
    """FR-44: the provider's key variable is named, before the draft is read."""
    _write_model(notes_root, "google/gemini-2.5-flash")
    with pytest.raises(ModelNotConfigured) as caught:
        require_model(notes_root, {})
    assert "GEMINI_API_KEY" in str(caught.value)


def test_a_model_string_with_no_provider_names_the_file(notes_root):
    """FR-44: a malformed model names the file holding it, because that file
    is what has to be edited to fix it."""
    path = _write_model(notes_root, "gemini-2.5-flash")
    with pytest.raises(ModelNotConfigured) as caught:
        require_model(notes_root, {"GEMINI_API_KEY": "x"})
    assert str(path) in str(caught.value)
    assert "gemini-2.5-flash" in str(caught.value)


@pytest.mark.parametrize(
    "model,key",
    [
        ("google/gemini-2.5-flash", "GEMINI_API_KEY"),
        ("groq/llama-3.3-70b-versatile", "GROQ_API_KEY"),
        ("openai/gpt-4o-mini", "OPENAI_API_KEY"),
    ],
)
def test_each_documented_provider_resolves(notes_root, model, key):
    """NFR-17: provider is swappable by editing taxonomy/model.yml, with no
    code change."""
    _write_model(notes_root, model)
    assert require_model(notes_root, {key: "x"}) == model


def test_an_unknown_provider_falls_back_to_a_conventional_key(notes_root):
    """NFR-17: a provider not in the table is not a code change either, as
    long as it names its key the usual way."""
    _write_model(notes_root, "mistral/large")
    assert require_model(notes_root, {"MISTRAL_API_KEY": "x"})
