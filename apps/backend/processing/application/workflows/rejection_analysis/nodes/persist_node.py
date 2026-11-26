"""PersistNode — writes the generated rejection analysis into the Applications
context.

Upserts the single current analysis row for the application
(``application.rejection_analyses``) snapshotting the optional rejection
message that grounded it. Emits ``RejectionAnalysisGenerated`` through the
Applications context publisher (best-effort, in-memory collector — rule 16).
"""

from __future__ import annotations

from datetime import datetime, UTC
from typing import Any

from applications.domain.event_publisher import ApplicationEventPublisher, InMemoryEventCollector
from applications.domain.events import RejectionAnalysisGenerated
from processing.application.workflows import progress_ops
from processing.domain.enums import ExecutionStatus
from processing.domain.workflow.rejection_analysis_state import (
    RejectionAnalysisState,
)

NODE_ID = "persist"


class PersistNode:
    def __init__(
        self,
        rejection_repo: Any,
        event_publisher: Any | None = None,
        domain_publisher: ApplicationEventPublisher | None = None,
    ):
        self._analyses = rejection_repo
        self._events = event_publisher
        self._domain = domain_publisher or InMemoryEventCollector()

    def __call__(self, state: RejectionAnalysisState) -> RejectionAnalysisState:
        progress_ops.start_step(self._events, state, NODE_ID)
        result = state.result or {}
        if not result:
            state.errors.append(f"[{NODE_ID}] No generation result to persist")
            state.status = ExecutionStatus.FAILED
            progress_ops.complete_step(self._events, state, NODE_ID)
            return state

        try:
            state.persisted_id = self._persist_analysis(state, result)
        except Exception as e:
            state.errors.append(f"[{NODE_ID}] Failed to persist analysis: {e}")
            state.status = ExecutionStatus.FAILED
        progress_ops.complete_step(self._events, state, NODE_ID)
        return state

    def _persist_analysis(self, state: RejectionAnalysisState, result: dict[str, Any]) -> str:
        now = datetime.now(UTC).isoformat()
        cause = result.get("primary_cause") or {}
        stored = self._analyses.save(
            {
                "application_id": state.application_id,
                "payload": result,
                "cause_category": cause.get("category") or "",
                "summary": result.get("summary") or "",
                "rejection_note": state.rejection_note or "",
                "generated_at": now,
                "created_at": now,
                "updated_at": now,
                "user_id": getattr(self._analyses, "_user_id", "") or "",
            }
        )
        self._emit(
            RejectionAnalysisGenerated(
                aggregate_id=state.application_id,
                application_id=state.application_id,
                analysis_id=stored["id"],
                cause_category=stored.get("cause_category") or "",
            )
        )
        return stored["id"]

    def _emit(self, event: Any) -> None:
        if self._domain is None:
            return
        try:
            self._domain.publish(event)
        except Exception:  # noqa: BLE001 — best-effort publishing
            pass
