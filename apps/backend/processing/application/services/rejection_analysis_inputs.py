"""Grounded context assembly for the Rejection Analysis workflow.

The rejection analysis is a *consumer* of existing Career Intelligence and of
the application's own history — it never re-analyzes a job, company or the
user. This module turns the application's tracked context (timeline, notes)
and the optional user-supplied rejection message into labeled prompt sections;
the job / skill / company / candidate sections are reused verbatim from
``application_intelligence_inputs``.
"""

from __future__ import annotations

from typing import Any

MAX_RECENT_NOTES = 5


def build_application_section(application: dict[str, Any] | None, timeline: list[dict[str, Any]] | None) -> str:
    """Format the application status + timeline as a prompt section."""
    if not application:
        return "APPLICATION:\n  (no data available)"
    lines = ["APPLICATION:"]
    lines.append(f"  current status: {application.get('status') or 'unknown'}")
    if application.get("applied_at"):
        lines.append(f"  applied at: {application['applied_at']}")
    events = sorted(
        timeline or [], key=lambda e: e.get("changed_at") or "", reverse=False
    )
    if events:
        lines.append("  status timeline (chronological):")
        for event in events:
            changed_at = f" at {event['changed_at']}" if event.get("changed_at") else ""
            lines.append(f"    - {event.get('status')}{changed_at}")
    else:
        lines.append("  (no timeline recorded)")
    return "\n".join(lines)


def build_rejection_message_section(rejection_note: str | None) -> str:
    """Format the optional user-supplied rejection message.

    Absence of a message is explicit — the prompt tells the model to reason
    from the tracked signal instead of inventing a communicated cause.
    """
    text = (rejection_note or "").strip()
    if text:
        return f"REJECTION MESSAGE (user-provided, usually copied from an email):\n  \"{text}\""
    return (
        "REJECTION MESSAGE (user-provided): (none provided — no direct feedback "
        "was captured; infer the most likely cause from the signal below and "
        "mark the confidence accordingly)"
    )


def build_notes_section(notes: list[dict[str, Any]] | None) -> str:
    """Format the application's recent activity notes (newest first)."""
    recent = (notes or [])[:MAX_RECENT_NOTES]
    if not recent:
        return "RECENT NOTES:\n  (no notes recorded)"
    lines = ["RECENT NOTES (user's own words, newest first):"]
    for note in recent:
        content = (note.get("content") or "").strip()
        if content:
            when = f" ({note.get('created_at')})" if note.get("created_at") else ""
            lines.append(f"  - {content}{when}")
    return "\n".join(lines)


def build_rejection_context(
    rejection_note: str | None,
    application: dict[str, Any] | None,
    timeline: list[dict[str, Any]] | None,
    notes: list[dict[str, Any]] | None,
) -> dict[str, str]:
    """Assemble the application-history sections consumed by the analysis prompt.

    Returned as a map so the prompt builder merges them with the Career
    Intelligence sections (job / job_skills / company / candidate).
    """
    return {
        "application": build_application_section(application, timeline),
        "rejection_message": build_rejection_message_section(rejection_note),
        "notes": build_notes_section(notes),
    }
