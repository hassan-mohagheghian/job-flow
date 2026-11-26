"""Rejection analysis entities.

A ``RejectionAnalysis`` is the canonical, persisted AI analysis of why an
application was rejected, with actionable preparation hints for the next
application. One current analysis is kept per application (re-generated runs
overwrite it). The optional user-supplied rejection message (recruiter email,
rejection note) is snapshotted onto the analysis as its generation input.

Cross-context references (``job_id`` via the application) are logical
references only — there is no FK into the ``job`` schema (rule 15).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
import uuid

from applications.domain.entities.application import TimestampedEntity


class RejectionCause:
    """Fixed taxonomy of rejection causes the analysis classifies into.

    ``UNKNOWN`` covers "cannot be determined from the available signal" so the
    analysis never has to invent a cause.
    """

    SKILLS_MATCH = "skills_match"
    EXPERIENCE_LEVEL = "experience_level"
    PERFORMANCE_AT_INTERVIEW = "performance_at_interview"
    CANDIDATE_FIT = "candidate_fit"
    COMPENSATION = "compensation_or_budget"
    VISA_LOCATION = "visa_or_location"
    AVAILABILITY = "availability_or_start_date"
    PROCESS_VOLUME = "process_or_volume"
    POSTING_SIDE = "posting_side"
    UNKNOWN = "unknown_or_unclear"

    ALL = (
        SKILLS_MATCH,
        EXPERIENCE_LEVEL,
        PERFORMANCE_AT_INTERVIEW,
        CANDIDATE_FIT,
        COMPENSATION,
        VISA_LOCATION,
        AVAILABILITY,
        PROCESS_VOLUME,
        POSTING_SIDE,
        UNKNOWN,
    )

    LABELS = {
        SKILLS_MATCH: "Skills not matching",
        EXPERIENCE_LEVEL: "Experience level gap",
        PERFORMANCE_AT_INTERVIEW: "Interview performance",
        CANDIDATE_FIT: "Profile-fit decision",
        COMPENSATION: "Compensation / budget",
        VISA_LOCATION: "Visa / location constraints",
        AVAILABILITY: "Availability / start date",
        PROCESS_VOLUME: "High application volume",
        POSTING_SIDE: "Posting side (role filled / closed)",
        UNKNOWN: "Not clearly communicated",
    }

    @classmethod
    def label_for(cls, category: str | None) -> str:
        return cls.LABELS.get(category or "", cls.LABELS[cls.UNKNOWN])


@dataclass
class RejectionAnalysis(TimestampedEntity):
    """The current AI rejection analysis for an application."""

    id: str = field(default_factory=lambda: str(uuid.uuid7()))
    application_id: str = ""
    """One analysis per application — always the latest (upsert on re-run)."""
    payload: dict[str, Any] = field(default_factory=dict)
    """Validated analysis payload (summary, primary_cause, gaps, hints)."""
    cause_category: str = RejectionCause.UNKNOWN
    """Denormalized primary-cause category for aggregations."""
    summary: str = ""
    rejection_note: str = ""
    """Snapshot of the user's rejection message at generation time ('' if none)."""
    generated_at: str | None = None

    @property
    def cause_label(self) -> str:
        return RejectionCause.label_for(self.cause_category)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "application_id": self.application_id,
            "payload": self.payload,
            "cause_category": self.cause_category,
            "summary": self.summary,
            "rejection_note": self.rejection_note,
            "generated_at": self.generated_at,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


__all__ = [
    "RejectionCause",
    "RejectionAnalysis",
]
