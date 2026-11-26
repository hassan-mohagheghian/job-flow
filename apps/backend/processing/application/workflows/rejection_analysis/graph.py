"""RejectionAnalysisGraph — LangGraph workflow that analyzes why an application
was rejected (from the optional rejection message + tracked context) and
persists the cause + preparation hints.

    Flow:

    Application
    ↓
    LoadContext → Generate → Persist
    → ApplicationReady | ExecutionFailed

One LLM call. The message is optional: without it the analysis reasons from
the persisted job analysis, company intelligence, candidate profile, timeline
and notes. Node ids mirror the ApplicationIntelligence workflow so
``progress_ops`` and ``ApplicationWorkflowStepMapper`` render the same step
tree (target_type "application" for SSE).
"""

from __future__ import annotations

from typing import Any

from langgraph.graph import START, END, StateGraph

from processing.application.workflows.application_intelligence.nodes import (
    ApplicationReadyNode,
    ExecutionFailedNode,
)
from processing.application.workflows.rejection_analysis.nodes import (
    GenerateNode,
    LoadContextNode,
    PersistNode,
)
from processing.domain.enums import ExecutionStatus
from processing.domain.workflow.rejection_analysis_state import (
    RejectionAnalysisState,
)

NODE_LOAD_CONTEXT = "load_context"
NODE_GENERATE = "generate"
NODE_PERSIST = "persist"
NODE_APPLICATION_READY = "application_ready"
NODE_EXECUTION_FAILED = "execution_failed"


class RejectionAnalysisGraph:
    def __init__(
        self,
        application_repo: Any,
        job_service: Any,
        analysis_repo: Any,
        company_service: Any,
        intelligence_repo: Any,
        profile_repo: Any,
        timeline_repo: Any,
        note_repo: Any,
        rejection_repo: Any,
        llm_service: Any | None = None,
        event_publisher: Any | None = None,
        domain_publisher: Any | None = None,
    ):
        self._applications = application_repo
        self._jobs = job_service
        self._analysis = analysis_repo
        self._companies = company_service
        self._intelligence = intelligence_repo
        self._profiles = profile_repo
        self._timeline = timeline_repo
        self._notes = note_repo
        self._rejections = rejection_repo
        self._llm = llm_service
        self._events = event_publisher
        self._domain = domain_publisher
        self._graph = self._build()

    def _build(self):
        graph = StateGraph(RejectionAnalysisState)

        graph.add_node(
            NODE_LOAD_CONTEXT,
            LoadContextNode(
                self._applications,
                self._jobs,
                self._analysis,
                self._companies,
                self._intelligence,
                self._profiles,
                self._timeline,
                self._notes,
                self._events,
            ),
        )
        graph.add_node(NODE_GENERATE, GenerateNode(self._llm, self._events))
        graph.add_node(
            NODE_PERSIST, PersistNode(self._rejections, self._events, self._domain)
        )
        graph.add_node(NODE_APPLICATION_READY, ApplicationReadyNode(self._events))
        graph.add_node(NODE_EXECUTION_FAILED, ExecutionFailedNode(self._events))

        graph.add_edge(START, NODE_LOAD_CONTEXT)

        graph.add_conditional_edges(
            NODE_LOAD_CONTEXT,
            self._after_load,
            {NODE_GENERATE: NODE_GENERATE, NODE_EXECUTION_FAILED: NODE_EXECUTION_FAILED},
        )
        graph.add_conditional_edges(
            NODE_GENERATE,
            self._after_generate,
            {NODE_PERSIST: NODE_PERSIST, NODE_EXECUTION_FAILED: NODE_EXECUTION_FAILED},
        )
        graph.add_conditional_edges(
            NODE_PERSIST,
            self._after_persist,
            {NODE_APPLICATION_READY: NODE_APPLICATION_READY, NODE_EXECUTION_FAILED: NODE_EXECUTION_FAILED},
        )

        graph.add_edge(NODE_APPLICATION_READY, END)
        graph.add_edge(NODE_EXECUTION_FAILED, END)

        return graph.compile()

    @staticmethod
    def _after_load(state: RejectionAnalysisState) -> str:
        return NODE_GENERATE if state.status != ExecutionStatus.FAILED else NODE_EXECUTION_FAILED

    @staticmethod
    def _after_generate(state: RejectionAnalysisState) -> str:
        return NODE_PERSIST if state.status != ExecutionStatus.FAILED else NODE_EXECUTION_FAILED

    @staticmethod
    def _after_persist(state: RejectionAnalysisState) -> str:
        return NODE_APPLICATION_READY if state.status != ExecutionStatus.FAILED else NODE_EXECUTION_FAILED

    def invoke(self, state: RejectionAnalysisState) -> RejectionAnalysisState:
        result = self._graph.invoke(state)
        if isinstance(result, dict):
            return RejectionAnalysisState(**result)
        return result
