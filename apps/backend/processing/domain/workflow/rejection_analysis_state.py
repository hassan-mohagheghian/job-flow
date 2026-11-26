"""RejectionAnalysisState — the workflow state for the rejection cause
analysis (why was this application rejected + preparation hints).

The state flows through the RejectionAnalysisGraph nodes:

    execution_id
    application_id
    job_id
    context           (job, job_skills, company, candidate, application,
                       rejection_message, notes)
    result            (schema-valid analysis payload)
    persisted_id      (rejection analysis row id)
    errors
    status

The state is Pydantic-based and type-safe. Nodes receive and return the full
state model.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from processing.domain.enums import ExecutionStatus
from processing.domain.workflow.workflow_progress import WorkflowProgress


class RejectionAnalysisState(BaseModel):
    execution_id: str
    application_id: str
    job_id: str = ""
    rejection_note: str | None = None
    """The optional user-supplied rejection message captured at load time."""
    context: dict[str, Any] = Field(default_factory=dict)
    result: dict[str, Any] | None = None
    persisted_id: str | None = None
    errors: list[str] = Field(default_factory=list)
    workflow_progress: WorkflowProgress | None = None
    status: ExecutionStatus = ExecutionStatus.CREATED
