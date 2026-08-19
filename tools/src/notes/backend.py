"""The LLM seam.

One protocol with one method, so every model call in the tool goes through a
single place. That is what lets the whole pipeline run offline against
FakeBackend, with no network and no API key (NFR-19).

Provider selection is one environment variable (NFR-17). Keys are read from
the environment and never from a committed file (NFR-25).
"""

import os
from collections.abc import Mapping
from typing import Protocol, runtime_checkable

from pydantic import BaseModel

MODEL_VAR = "NOTES_MODEL"

# FR-44. Only providers whose key variable does not follow the usual
# <PROVIDER>_API_KEY shape need a row here, which is what keeps adding one a
# matter of configuration rather than code (NFR-17).
PROVIDER_KEYS = {"google": "GEMINI_API_KEY"}


class ModelNotConfigured(Exception):
    """NOTES_MODEL, or the key its provider needs, is not set."""


@runtime_checkable
class Backend(Protocol):
    """FR-35: one method. Given the prompt, the schema to fill, and any
    feedback from a previous attempt, return a filled model."""

    def extract(self, text: str, schema: type[BaseModel], context: str) -> BaseModel:
        ...


def key_variable(provider: str) -> str:
    return PROVIDER_KEYS.get(provider, f"{provider.upper()}_API_KEY")


def require_model(env: Mapping[str, str] | None = None) -> str:
    """FR-44: refuse before any file is read, naming the missing variable.

    Failing here rather than after the draft is read means a misconfigured
    machine costs you an error message, not a half-finished run.
    """
    environment = os.environ if env is None else env

    model = environment.get(MODEL_VAR)
    if not model:
        raise ModelNotConfigured(
            f"{MODEL_VAR} is not set. It is a provider/model string, for"
            " example google/gemini-2.5-flash or groq/llama-3.3-70b-versatile"
        )

    provider, separator, name = model.partition("/")
    if not separator or not name:
        raise ModelNotConfigured(
            f"{MODEL_VAR} is {model}, which is not a provider/model string."
            " Try google/gemini-2.5-flash"
        )

    key = key_variable(provider)
    if not environment.get(key):
        raise ModelNotConfigured(f"{MODEL_VAR} is {model}, but {key} is not set")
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
