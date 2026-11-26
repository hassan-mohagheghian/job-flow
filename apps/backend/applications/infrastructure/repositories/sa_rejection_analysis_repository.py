"""SQLAlchemy implementation of the rejection analysis repository.

Upsert semantics: one current analysis row per application (re-running the
analysis overwrites it — the payload is replaced, generation history is not
kept). ``rejection_insights`` aggregates over rejected applications only; the
join against ``application.applications`` stays inside the context (rule 15).
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from applications.domain.entities.application import ApplicationStatus
from applications.domain.entities.rejection_analysis import RejectionCause
from applications.domain.repositories.rejection_analysis_repository import (
    IRejectionAnalysisRepository,
)
from applications.infrastructure.mappers import (
    rejection_analysis_model_to_dict,
)
from applications.infrastructure.models.application_model import (
    ApplicationModel,
    RejectionAnalysisModel,
)


class SQLAlchemyRejectionAnalysisRepository(IRejectionAnalysisRepository):
    """SQLAlchemy implementation of the rejection analysis repository."""

    def __init__(self, session: Session, user_id: str = ""):
        self._session = session
        self._user_id = user_id

    def get_by_application_id(self, application_id: str) -> dict[str, Any] | None:
        model = (
            self._session.query(RejectionAnalysisModel)
            .filter(RejectionAnalysisModel.application_id == application_id)
            .first()
        )
        return rejection_analysis_model_to_dict(model) if model else None

    def save(self, data: dict[str, Any]) -> dict[str, Any]:
        import json

        application_id = data.get("application_id") or ""
        model = (
            self._session.query(RejectionAnalysisModel)
            .filter(RejectionAnalysisModel.application_id == application_id)
            .first()
        )
        payload = json.dumps(data.get("payload") or {}, ensure_ascii=False)
        if model is None:
            model = RejectionAnalysisModel(id=data.get("id"), application_id=application_id)
            self._session.add(model)
        model.payload = payload
        model.cause_category = data.get("cause_category") or RejectionCause.UNKNOWN
        model.summary = data.get("summary") or ""
        model.rejection_note = data.get("rejection_note") or ""
        model.generated_at = data.get("generated_at")
        model.user_id = data.get("user_id") or self._user_id or ""
        model.updated_at = data.get("updated_at") or model.updated_at
        self._session.commit()
        self._session.refresh(model)
        return rejection_analysis_model_to_dict(model)

    def rejection_insights(self, user_id: str) -> dict[str, Any]:
        """Aggregated rejection insights for the user's rejected applications.

        - ``rejected_total`` / ``analyzed_total``: funnel counts.
        - ``top_causes``: analyses grouped by cause category (newest-first volume).
        - ``recent``: newest analysed items (application + analysis summary).
        """
        rejected = (
            self._session.query(ApplicationModel.id, ApplicationModel.job_id)
            .filter(ApplicationModel.user_id == user_id)
            .filter(ApplicationModel.status == ApplicationStatus.REJECTED)
            .subquery()
        )

        rejected_total = (
            self._session.query(func.count()).select_from(rejected).scalar()
        ) or 0

        analyzed_total = (
            self._session.query(func.count())
            .select_from(rejected)
            .join(
                RejectionAnalysisModel,
                RejectionAnalysisModel.application_id == rejected.c.id,
            )
            .scalar()
        ) or 0

        cause_rows = (
            self._session.query(
                RejectionAnalysisModel.cause_category,
                func.count().label("count"),
            )
            .select_from(rejected)
            .join(
                RejectionAnalysisModel,
                RejectionAnalysisModel.application_id == rejected.c.id,
            )
            .group_by(RejectionAnalysisModel.cause_category)
            .order_by(func.count().desc())
            .all()
        )
        top_causes = [
            {"category": category or RejectionCause.UNKNOWN, "count": int(count)}
            for category, count in cause_rows
        ]

        recent_rows = (
            self._session.query(RejectionAnalysisModel, rejected.c.job_id)
            .select_from(rejected)
            .join(
                RejectionAnalysisModel,
                RejectionAnalysisModel.application_id == rejected.c.id,
            )
            .order_by(RejectionAnalysisModel.created_at.desc())
            .limit(10)
            .all()
        )
        recent = []
        for analysis, job_id in recent_rows:
            item = rejection_analysis_model_to_dict(analysis)
            item["job_id"] = job_id
            recent.append(item)
        return {
            "rejected_total": rejected_total,
            "analyzed_total": analyzed_total,
            "top_causes": top_causes,
            "recent": recent,
        }
