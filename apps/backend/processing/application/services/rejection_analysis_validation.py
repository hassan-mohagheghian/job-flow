"""Strict schema validation for the Rejection Analysis LLM outputs.

Only output that validates against these models is accepted and persisted.
Anything else is rejected by the GenerateNode and surfaced as a clean,
user-facing error. Mirrors the JSON schema built by
``rejection_analysis_prompts``.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

from applications.domain.entities.rejection_analysis import RejectionCause

MAX_EVIDENCE = 3
MAX_GAPS = 5
MAX_HINTS = 5


def _clean_string_list(items: Any, limit: int) -> list[str]:
    if not items:
        return []
    values = [str(item or "").strip() for item in items]
    return [value for value in values if value][:limit]


def _coerce_confidence(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(1.0, number))


class PrimaryCause(BaseModel):
    """The classified primary rejection cause."""

    category: str = RejectionCause.UNKNOWN
    label: str = ""
    confidence: float = 0.0
    evidence: list[str] = Field(default_factory=list)

    @field_validator("category")
    @classmethod
    def validate_category(cls, v: Any) -> str:
        value = str(v or "").strip()
        if value not in RejectionCause.ALL:
            return RejectionCause.UNKNOWN
        return value

    @field_validator("confidence", mode="before")
    @classmethod
    def clamp_confidence(cls, v: Any) -> float:
        return _coerce_confidence(v)

    @field_validator("evidence", mode="before")
    @classmethod
    def limit_evidence(cls, v: Any) -> list[str]:
        return _clean_string_list(v, MAX_EVIDENCE)

    @model_validator(mode="after")
    def default_label(self) -> "PrimaryCause":
        if not self.label:
            self.label = RejectionCause.label_for(self.category)
        return self


class AnalysisOutput(BaseModel):
    """The canonical, schema-valid rejection analysis the LLM must return."""

    summary: str = ""
    primary_cause: PrimaryCause
    gaps: list[str] = Field(default_factory=list)
    preparation_hints: list[str] = Field(default_factory=list)

    @field_validator("gaps", mode="before")
    @classmethod
    def limit_gaps(cls, v: Any) -> list[str]:
        return _clean_string_list(v, MAX_GAPS)

    @field_validator("preparation_hints", mode="before")
    @classmethod
    def limit_hints(cls, v: Any) -> list[str]:
        return _clean_string_list(v, MAX_HINTS)

    def dump_payload(self) -> dict[str, Any]:
        return {
            "summary": self.summary,
            "primary_cause": self.primary_cause.model_dump(),
            "gaps": self.gaps,
            "preparation_hints": self.preparation_hints,
        }
