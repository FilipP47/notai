"""The LLM seam.

One protocol with one method, so every model call in the tool goes through a
single place. That is what lets the whole pipeline run offline against
FakeBackend, with no network and no API key (NFR-19).

Provider selection is one line in taxonomy/model.yml (NFR-17). Keys are read
from the environment and never from a committed file (NFR-25).

The split is deliberate. A model is a setting you pick once and keep, so it
belongs with the other settings the author curates. A key is a secret, so it
belongs nowhere on disk.
"""

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Protocol, runtime_checkable

import yaml
from pydantic import BaseModel

# FR-44. Beside tags.yml and review.yml, and read the same way: the file may
# be absent, and a missing key falls back rather than failing.
MODEL_FILE = Path("taxonomy") / "model.yml"
DEFAULT_MODEL = "google/gemini-2.5-flash"

# FR-44. Only providers whose key variable does not follow the usual
# <PROVIDER>_API_KEY shape need a row here, which is what keeps adding one a
# matter of configuration rather than code (NFR-17).
PROVIDER_KEYS = {"google": "GEMINI_API_KEY"}


class ModelNotConfigured(Exception):
    """The configured model is unusable, or the key it needs is not set."""


@runtime_checkable
class Backend(Protocol):
    """FR-35: one method. Given the prompt, the schema to fill, and any
    feedback from a previous attempt, return a filled model."""

    def extract(self, text: str, schema: type[BaseModel], context: str) -> BaseModel:
        ...


def key_variable(provider: str) -> str:
    return PROVIDER_KEYS.get(provider, f"{provider.upper()}_API_KEY")


def load_model(notes_root: Path) -> str:
    """FR-44: the model is a provider/model string in taxonomy/model.yml.

    Absent file or absent key falls back to DEFAULT_MODEL, so a notes root
    that has never been configured still runs.
    """
    path = notes_root / MODEL_FILE
    if not path.exists():
        return DEFAULT_MODEL

    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return str(data.get("model") or DEFAULT_MODEL)


def require_model(notes_root: Path, env: Mapping[str, str] | None = None) -> str:
    """FR-44: refuse before the draft is read, naming what has to be fixed.

    Failing here rather than mid-run means a misconfigured machine costs you
    an error message, not a half-finished run.
    """
    environment = os.environ if env is None else env
    model = load_model(notes_root)

    provider, separator, name = model.partition("/")
    if not separator or not name:
        raise ModelNotConfigured(
            f"model is {model} in {notes_root / MODEL_FILE}, which is not a"
            f" provider/model string. Try {DEFAULT_MODEL}"
        )

    key = key_variable(provider)
    if not environment.get(key):
        raise ModelNotConfigured(f"the model is {model}, but {key} is not set")
    return model


class FakeBackend:
    """FR-37: canned responses, used by the test suite.

    Each payload is validated against the schema it is handed, so a payload
    with a bad tag produces a real ValidationError rather than a simulated
    one, and the retry loop is exercised the way a real bad response would
    exercise it. A payload that is an exception is raised instead.
    """

    def __init__(self, *payloads: object) -> None:
        self.payloads = list(payloads)
        self.calls: list["Call"] = []

    def extract(self, text: str, schema: type[BaseModel], context: str) -> BaseModel:
        self.calls.append(Call(text, schema, context))
        payload = self.payloads[min(len(self.calls) - 1, len(self.payloads) - 1)]
        if isinstance(payload, BaseException):
            raise payload
        return schema.model_validate(payload)


class Call:
    """One recorded call, so a test can assert what the backend was told."""

    def __init__(self, text: str, schema: type[BaseModel], context: str) -> None:
        self.text, self.schema, self.context = text, schema, context


class InstructorBackend:
    """FR-36: the real one. Deliberately thin, because everything worth
    testing lives on the other side of the protocol."""

    def __init__(self, model: str) -> None:
        self.model = model
        self._client = None

    def _client_for(self):
        if self._client is None:
            import instructor

            self._client = instructor.from_provider(self.model)
        return self._client

    def extract(self, text: str, schema: type[BaseModel], context: str) -> BaseModel:
        messages = [{"role": "user", "content": text}]
        if context:
            messages.append({"role": "user", "content": context})
        return self._client_for().chat.completions.create(
            response_model=schema, messages=messages, max_retries=0
        )
