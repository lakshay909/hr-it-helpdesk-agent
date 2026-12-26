from functools import lru_cache
from typing import Literal

from langchain.chat_models import init_chat_model
from pydantic import BaseModel, Field

from .config import settings


class Verdict(BaseModel):
    """Safety and scope decision about one employee message."""

    label: Literal["hr_it", "small_talk", "out_of_scope", "injection"] = Field(
        description="The single best label for the message"
    )


class Grounding(BaseModel):
    """Whether an answer is backed by the evidence it was written from."""

    problem: str = Field(description="The first unsupported statement and why, or empty")
    states_policy: bool = Field(description="True if the answer states any company policy rule")
    supported: bool = Field(description="True only if every factual statement passes")


def _model(name: str, max_tokens: int, timeout: int, groq_effort: str):
    options = {"max_tokens": max_tokens, "timeout": timeout}
    if name.startswith("groq:"):
        # The free plan allows 8,000 tokens a minute, so keep requests small and wait out a 429.
        options |= {"max_tokens": 1500, "reasoning_effort": groq_effort, "max_retries": 5, "temperature": 0}
    return init_chat_model(name, **options)


@lru_cache
def chat_model():
    return _model(settings.llm_model, max_tokens=8000, timeout=60, groq_effort="low")


@lru_cache
def _checker():
    # Spotting impersonation needs a little more reasoning than writing the answer does.
    name = settings.guard_model or settings.llm_model
    return _model(name, max_tokens=4000, timeout=30, groq_effort="medium")


# json_schema rather than a forced tool call: current Claude models reject forced tools.
@lru_cache
def guard_model():
    return _checker().with_structured_output(Verdict, method="json_schema")


@lru_cache
def grounding_model():
    return _checker().with_structured_output(Grounding, method="json_schema")
