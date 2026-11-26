"""Rejection analysis repository interface."""

from abc import ABC, abstractmethod
from typing import Any


class IRejectionAnalysisRepository(ABC):
    """Data access for the current RejectionAnalysis row of an application."""

    @abstractmethod
    def get_by_application_id(self, application_id: str) -> dict[str, Any] | None:
        """Get the current analysis for an application, or None."""
        ...

    @abstractmethod
    def save(self, data: dict[str, Any]) -> dict[str, Any]:
        """Upsert the current analysis for the application. Returns the stored dict."""
        ...

    @abstractmethod
    def rejection_insights(self, user_id: str) -> dict[str, Any]:
        """Aggregated insight payload over the user's rejected applications."""
        ...
