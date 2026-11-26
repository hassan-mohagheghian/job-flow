"""Rejection Analysis prompt builders.

Produces a versioned prompt plus its strict output JSON schema. The LLM call
always goes through LLMService (AGENTS.md rule #1) and the result is validated
against the mirrored Pydantic models in ``rejection_analysis_validation``.

The analysis explains why an application was most likely rejected and gives
actionable preparation hints. The rejection message is OPTIONAL: when absent,
the model reasons from the tracked signal (job analysis concerns, timeline,
notes) and lowers its confidence instead of inventing a communicated cause.
"""

from __future__ import annotations

import json
from typing import Any

from applications.domain.entities.rejection_analysis import RejectionCause

REJECTION_ANALYSIS_PROMPT_VERSION = "1.0.0"
REJECTION_ANALYSIS_SCHEMA_VERSION = "1.0.0"

_CATEGORIES_LIST = ", ".join(RejectionCause.ALL)


def build_analysis_output_schema() -> dict[str, Any]:
    """JSON schema for the rejection analysis output."""
    return {
        "type": "object",
        "properties": {
            "summary": {"type": "string"},
            "primary_cause": {
                "type": "object",
                "properties": {
                    "category": {
                        "type": "string",
                        "enum": list(RejectionCause.ALL),
                    },
                    "label": {"type": "string"},
                    "confidence": {"type": "number"},
                    "evidence": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                },
                "required": ["category", "label", "confidence", "evidence"],
            },
            "gaps": {"type": "array", "items": {"type": "string"}},
            "preparation_hints": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["summary", "primary_cause", "gaps", "preparation_hints"],
    }


def _sections(context: dict[str, str], keys: list[str]) -> str:
    return "\n\n".join(context.get(k) or f"{k.upper()}:\n  (no data available)" for k in keys)


def build_analysis_prompt(context: dict[str, str]) -> str:
    """Build the rejection-cause analysis prompt (grounded)."""
    schema = json.dumps(build_analysis_output_schema(), indent=2)
    return f"""You are a senior career advisor analyzing why a job application was rejected, and advising the candidate on what to prepare better next time.

Analyze the outcome and respond with a structured analysis that:
1. Identifies the PRIMARY cause of the rejection. Use the rejection message first when one is provided; otherwise infer the most likely cause from the signal below (job analysis concerns, missing skill matches, timeline, notes) and keep the confidence LOW.
2. Sets "category" to exactly one of: {_CATEGORIES_LIST}.
3. Keeps "label" short and human-readable (max 8 words) — e.g. "Missing required Kafka skill", "Seniority mismatch".
4. Sets "confidence" between 0 and 1 — how certain you are this is the primary cause (use <= 0.4 when no rejection message was provided).
5. Backs the verdict with up to 3 concrete "evidence" bullets, each quoting or pointing to the actual signal (message text, a job requirement, a timeline step, a concern).
6. Lists up to 5 realistic "gaps" (skills, experience aspects, preparation, or coverage issues) that plausibly contributed — grounded ONLY in the job requirements and candidate profile; do not invent gaps the job does not imply.
7. Gives up to 5 practical "preparation_hints" — specific, actionable steps the candidate can take to improve the next application or interview (e.g. build a Kafka portfolio project, quantify achievements with metrics, prepare answers to scale questions). Hints must be concrete and tied to the gaps, never generic filler.
8. Writes "summary" in one to three plain sentences (max 60 words) that a job seeker immediately understands.

{_sections(context, ["job", "job_skills", "company", "candidate", "application", "rejection_message", "notes"])}

CONSTRAINTS:
- Ground everything in the material above. Never invent recruiter statements, facts, or feedback that is not present.
- If the signal is too weak to name anything more specific, use the "unknown_or_unclear" category and focus the hints on improving the demonstrable match for THIS application.
- Keep every string plain prose: no markdown formatting, no bullet characters, no addressing the reader by name.

Respond ONLY with valid JSON matching exactly this schema:

{schema}
"""
