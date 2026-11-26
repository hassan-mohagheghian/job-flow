"""Tests for the Rejection Analysis workflow.

Covers:
- Context assembly (application history + optional rejection message)
- Prompt builder + output schema
- Validation models (AnalysisOutput / PrimaryCause)
- Nodes (LoadContext, Generate, Persist) with fake repos + mock LLM
- The RejectionAnalysisGraph end-to-end
"""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from applications.domain.entities.rejection_analysis import RejectionCause
from processing.application.services.application_intelligence_inputs import (
    build_application_context,
)
from processing.application.services.rejection_analysis_inputs import (
    build_application_section,
    build_notes_section,
    build_rejection_context,
    build_rejection_message_section,
)
from processing.application.services.rejection_analysis_prompts import (
    REJECTION_ANALYSIS_PROMPT_VERSION,
    build_analysis_output_schema,
    build_analysis_prompt,
)
from processing.application.services.rejection_analysis_validation import (
    AnalysisOutput,
)
from processing.application.workflows.rejection_analysis import RejectionAnalysisGraph
from processing.application.workflows.rejection_analysis.nodes import (
    GenerateNode,
    LoadContextNode,
    PersistNode,
)
from processing.application.workflows import progress_ops
from processing.domain.enums import ExecutionStatus
from processing.domain.workflow.rejection_analysis_state import (
    RejectionAnalysisState,
)


# --------------------------------------------------------------------------- #
# Fakes
# --------------------------------------------------------------------------- #


def _job(**overrides) -> dict:
    data = {
        "id": "job-uuid-1",
        "title": "Senior Backend Engineer",
        "company": "Acme GmbH",
        "company_id": "company-uuid-1",
        "location": "Berlin, Germany",
        "salary": "90k",
        "visa": "sponsored",
        "industry": "fintech",
        "domain": "payments",
        "description": "Python, Postgres, Kafka.",
    }
    data.update(overrides)
    return data


def _analysis(**overrides) -> dict:
    payload = {
        "scores": {"fit": 85, "success": 70},
        "scores_explanation": {
            "fit_factors": ["Python backend"],
            "success_factors": ["Senior level"],
            "concerns": ["No Kafka"],
        },
        "recommendation": "apply",
        "apply_reason": "Strong stack overlap.",
        "summary": {"summary": "Backend role at Acme.", "resume_fit": "Strong fit.", "note": ""},
        "skills": [
            {"name": "python", "category": "backend", "level": 4, "status": "matched", "evidence": "posted"},
            {"name": "kafka", "category": "data", "level": 1, "status": "missing", "evidence": "posted"},
        ],
        "insights": ["Mention Kafka coursework"],
    }
    data = {"job_id": "job-uuid-1", "payload": payload, "generated_at": "2026-01-01T00:00:00Z"}
    data.update(overrides)
    return data


def _company() -> dict:
    return {"id": "company-uuid-1", "name": "Acme GmbH", "website": "https://acme.de", "domain": "acme.de", "country": "Germany"}


def _intelligence() -> dict:
    return {"company_id": "company-uuid-1", "overview": "A Berlin fintech.", "visa_analysis": "Full visa sponsorship."}


def _profile() -> dict:
    return {
        "id": "profile-uuid-1",
        "name": "Hassan",
        "title": "Senior Software Engineer",
        "summary": "7 years building payment systems.",
        "skills": [{"name": "python", "level": 4}],
        "experiences": [{"company": "FinTech Co", "role": "Senior Engineer"}],
    }


def _application(**overrides) -> dict:
    data = {
        "id": "app-1",
        "job_id": "job-uuid-1",
        "status": "rejected",
        "applied_at": "2026-10-01",
        "rejection_note": "We decided to move forward with other candidates.",
    }
    data.update(overrides)
    return data


def _timeline() -> list[dict]:
    return [
        {"id": "ev-1", "application_id": "app-1", "status": "seen", "changed_at": "2026-09-20"},
        {"id": "ev-2", "application_id": "app-1", "status": "applied", "changed_at": "2026-10-01"},
        {"id": "ev-3", "application_id": "app-1", "status": "rejected", "changed_at": "2026-10-10"},
    ]


def _notes(**overrides) -> list[dict]:
    data = [
        {"id": "note-1", "application_id": "app-1", "content": "Rejected after 2 weeks.", "created_at": "2026-10-10"},
        {"id": "note-2", "application_id": "app-1", "content": "Interview went well.", "created_at": "2026-09-25"},
    ]
    return data


class FakeApplicationRepo:
    def __init__(self, application=None):
        self._app = application

    def get_by_id(self, application_id):
        return self._app


class FakeJobService:
    def __init__(self, job=None):
        self._job = job

    def get_job(self, job_id):
        return self._job


class FakeAnalysisRepo:
    def __init__(self, analysis=None):
        self._analysis = analysis

    def get_by_job_id(self, job_id):
        return self._analysis


class FakeCompanyService:
    def __init__(self, company=None):
        self._company = company

    def get_company(self, company_id):
        return self._company


class FakeIntelligenceRepo:
    def __init__(self, intelligence=None):
        self._intelligence = intelligence

    def get_by_company_id(self, company_id):
        return self._intelligence


class FakeProfileRepo:
    def __init__(self, profile=None):
        self._profile = profile

    def get_current_profile(self):
        return self._profile


class FakeTimelineRepo:
    def __init__(self, timeline=None):
        self._timeline = timeline

    def list_for_application(self, application_id):
        return self._timeline


class FakeNoteRepo:
    def __init__(self, notes=None):
        self._notes = notes

    def list_for_application(self, application_id):
        return self._notes


class FakeRejectionRepo:
    def __init__(self, user_id: str = "test-user"):
        self.rows = []
        self._next = 1
        self._user_id = user_id

    def get_by_application_id(self, application_id):
        return next((r for r in self.rows if r["application_id"] == application_id), None)

    def save(self, data):
        existing = self.get_by_application_id(data["application_id"])
        if existing:
            existing.update(data)
            return existing
        stored = dict(data, id=f"rej-{self._next}")
        self._next += 1
        self.rows.append(stored)
        return stored


class FakeLLM:
    def __init__(self, content=None, error=None):
        self._content = content
        self._error = error
        self.calls = []

    def generate_structured(self, prompt, schema=None, timeout=None):
        self.calls.append({"prompt": prompt, "schema": schema, "timeout": timeout})
        if self._error is not None:
            raise self._error
        return type("Resp", (), {"content": self._content})


class RecordingEventPublisher:
    def __init__(self):
        self.events = []

    def publish(self, event_name, execution_id, job_id, status, **kwargs):
        self.events.append((event_name, execution_id, job_id, status, kwargs))


class CollectingEventPublisher:
    def __init__(self):
        self.events = []

    def publish(self, event):
        self.events.append(event)


def _career_context() -> dict[str, str]:
    return build_application_context(_job(), _analysis(), _company(), _intelligence(), _profile())


_VALID_PAYLOAD = {
    "summary": "Likely rejected due to the missing Kafka skill.",
    "primary_cause": {
        "category": "skills_match",
        "label": "Missing Kafka skill",
        "confidence": 0.6,
        "evidence": ["No Kafka in profile", "Job requires Kafka"],
    },
    "gaps": ["Kafka", "Streaming pipelines"],
    "preparation_hints": ["Build a Kafka portfolio project", "Quantify pipeline throughput"],
}


def _state() -> RejectionAnalysisState:
    state = RejectionAnalysisState(
        execution_id="exec-1",
        application_id="app-1",
    )
    state.workflow_progress = progress_ops.build_initial_progress("exec-1", "application")
    return state


def _load_context_node() -> LoadContextNode:
    return LoadContextNode(
        FakeApplicationRepo(_application()),
        FakeJobService(_job()),
        FakeAnalysisRepo(_analysis()),
        FakeCompanyService(_company()),
        FakeIntelligenceRepo(_intelligence()),
        FakeProfileRepo(_profile()),
        FakeTimelineRepo(_timeline()),
        FakeNoteRepo(_notes()),
    )


# --------------------------------------------------------------------------- #
# Context assembly
# --------------------------------------------------------------------------- #


class TestContextAssembly:
    def test_rejection_message_present_quotes_text(self):
        text = build_rejection_message_section("Not a fit")
        assert '"Not a fit"' in text
        assert "REJECTION MESSAGE" in text
        assert "none provided" not in text

    def test_rejection_message_absent_is_explicit(self):
        text = build_rejection_message_section("")
        assert "none provided" in text
        assert "confidence" in text

    def test_application_section_orders_timeline_chronologically(self):
        text = build_application_section(_application(), _timeline())
        lines = [l for l in text.splitlines() if l.strip().startswith("- ")]
        assert [l.split()[1] for l in lines] == ["seen", "applied", "rejected"]

    def test_notes_section_newest_first_truncates(self):
        notes = [{"id": str(i), "content": f"note {i}", "created_at": f"2026-10-1{i}"} for i in range(7, 0, -1)]
        text = build_notes_section(notes)
        assert "note 7" in text
        assert "note 3" in text
        assert "note 2" not in text

    def test_notes_section_empty(self):
        assert "(no notes recorded)" in build_notes_section([])

    def test_application_section_missing(self):
        assert "(no data available)" in build_application_section(None, None)

    def test_rejection_context_sections(self):
        ctx = build_rejection_context(
            "We moved forward with others.", _application(), _timeline(), _notes()
        )
        assert set(ctx) == {"application", "rejection_message", "notes"}
        assert ctx["rejection_message"].startswith("REJECTION MESSAGE")
        assert "We moved forward with others." in ctx["rejection_message"]

    def test_full_merges_career_context(self):
        ctx = _career_context()
        ctx.update(build_rejection_context("", _application(), _timeline(), _notes()))
        assert all(
            k in ctx
            for k in ("job", "job_skills", "company", "candidate", "application", "rejection_message", "notes")
        )


# --------------------------------------------------------------------------- #
# Prompt builder + schema
# --------------------------------------------------------------------------- #


class TestPrompts:
    def _full_context(self, rejection_note=""):
        ctx = _career_context()
        ctx.update(build_rejection_context(rejection_note, _application(), _timeline(), _notes()))
        return ctx

    def test_prompt_lists_all_categories(self):
        prompt = build_analysis_prompt(self._full_context())
        for category in RejectionCause.ALL:
            assert category in prompt

    def test_prompt_includes_rejection_message(self):
        prompt = build_analysis_prompt(self._full_context("We moved forward with others."))
        assert "We moved forward with others." in prompt

    def test_prompt_without_message_states_absence(self):
        prompt = build_analysis_prompt(self._full_context(""))
        assert "none provided" in prompt
        assert "LOW" in prompt

    def test_prompt_requires_low_confidence_without_message(self):
        prompt = build_analysis_prompt(self._full_context(""))
        assert "confidence" in prompt

    def test_output_schema_shape(self):
        schema = build_analysis_output_schema()
        assert schema["required"] == ["summary", "primary_cause", "gaps", "preparation_hints"]
        cause = schema["properties"]["primary_cause"]
        assert set(cause["required"]) == {"category", "label", "confidence", "evidence"}

    def test_prompt_version_constant(self):
        assert REJECTION_ANALYSIS_PROMPT_VERSION == "1.0.0"

    def test_prompt_grounded_in_career_context(self):
        prompt = build_analysis_prompt(self._full_context("Not a fit."))
        assert "Acme GmbH" in prompt
        assert "kafka" in prompt
        assert "Hassan" in prompt
        assert "rejected" in prompt


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #


class TestValidation:
    def test_analysis_output_valid(self):
        payload = AnalysisOutput.model_validate(_VALID_PAYLOAD).dump_payload()
        assert payload["summary"] == _VALID_PAYLOAD["summary"]
        assert payload["primary_cause"]["category"] == "skills_match"
        assert payload["primary_cause"]["confidence"] == 0.6
        assert payload["gaps"] == ["Kafka", "Streaming pipelines"]

    def test_unknown_category_coerced(self):
        payload = AnalysisOutput.model_validate(
            {**_VALID_PAYLOAD, "primary_cause": {**_VALID_PAYLOAD["primary_cause"], "category": "bogus"}}
        ).dump_payload()
        assert payload["primary_cause"]["category"] == RejectionCause.UNKNOWN

    def test_confidence_clamped(self):
        payload = AnalysisOutput.model_validate(
            {**_VALID_PAYLOAD, "primary_cause": {**_VALID_PAYLOAD["primary_cause"], "confidence": 7}}
        ).dump_payload()
        assert payload["primary_cause"]["confidence"] == 1.0
        payload = AnalysisOutput.model_validate(
            {**_VALID_PAYLOAD, "primary_cause": {**_VALID_PAYLOAD["primary_cause"], "confidence": "x"}}
        ).dump_payload()
        assert payload["primary_cause"]["confidence"] == 0.0

    def test_lists_truncated_and_empty_items_dropped(self):
        payload = AnalysisOutput.model_validate(
            {
                "summary": "s",
                "primary_cause": {
                    "category": "skills_match",
                    "label": "l",
                    "confidence": 0.5,
                    "evidence": ["a", "", "b", "c", "d"],
                },
                "gaps": ["a", "b", "c", "d", "e", "f", "g"],
                "preparation_hints": ["a", "b", "c", "d", "e", "f"],
            }
        ).dump_payload()
        assert payload["primary_cause"]["evidence"] == ["a", "b", "c"]
        assert payload["gaps"] == ["a", "b", "c", "d", "e"]
        assert payload["preparation_hints"] == ["a", "b", "c", "d", "e"]

    def test_missing_primary_cause_fails(self):
        with pytest.raises(ValidationError):
            AnalysisOutput.model_validate({"summary": "s", "gaps": [], "preparation_hints": []})

    def test_label_defaults_to_category_label(self):
        payload = AnalysisOutput.model_validate(
            {**_VALID_PAYLOAD, "primary_cause": {"category": RejectionCause.VISA_LOCATION, "confidence": 0.2}}
        ).dump_payload()
        assert payload["primary_cause"]["label"] == "Visa / location constraints"


# --------------------------------------------------------------------------- #
# LoadContextNode
# --------------------------------------------------------------------------- #


class TestLoadContextNode:
    def test_loads_context_with_rejection_note(self):
        state = _load_context_node()(_state())
        assert state.status != ExecutionStatus.FAILED
        assert state.job_id == "job-uuid-1"
        assert state.rejection_note == "We decided to move forward with other candidates."
        for key in ("job", "job_skills", "company", "candidate", "application", "rejection_message", "notes"):
            assert key in state.context

    def test_missing_rejection_note_is_tolerated(self):
        node = LoadContextNode(
            FakeApplicationRepo(_application(rejection_note=None)),
            FakeJobService(_job()),
            FakeAnalysisRepo(_analysis()),
            FakeCompanyService(_company()),
            FakeIntelligenceRepo(_intelligence()),
            FakeProfileRepo(_profile()),
            FakeTimelineRepo(_timeline()),
            FakeNoteRepo(_notes()),
        )
        state = node(_state())
        assert state.status != ExecutionStatus.FAILED
        assert not state.rejection_note
        assert "none provided" in state.context["rejection_message"]

    def test_missing_application_fails(self):
        node = LoadContextNode(
            FakeApplicationRepo(None),
            FakeJobService(_job()),
            FakeAnalysisRepo(_analysis()),
            FakeCompanyService(_company()),
            FakeIntelligenceRepo(_intelligence()),
            FakeProfileRepo(_profile()),
            FakeTimelineRepo(_timeline()),
            FakeNoteRepo(_notes()),
        )
        state = node(_state())
        assert state.status == ExecutionStatus.FAILED

    def test_missing_job_fails(self):
        node = LoadContextNode(
            FakeApplicationRepo(_application()),
            FakeJobService(None),
            FakeAnalysisRepo(_analysis()),
            FakeCompanyService(_company()),
            FakeIntelligenceRepo(_intelligence()),
            FakeProfileRepo(_profile()),
            FakeTimelineRepo(_timeline()),
            FakeNoteRepo(_notes()),
        )
        state = node(_state())
        assert state.status == ExecutionStatus.FAILED


# --------------------------------------------------------------------------- #
# GenerateNode
# --------------------------------------------------------------------------- #


class TestGenerateNode:
    def _ready_state(self, rejection_note=None):
        state = _state()
        state.rejection_note = rejection_note
        state.context = _career_context()
        state.context.update(
            build_rejection_context(rejection_note, _application(), _timeline(), _notes())
        )
        return state

    def test_generation_with_message(self):
        state = self._ready_state("Not a fit.")
        state = GenerateNode(FakeLLM(content=json.dumps(_VALID_PAYLOAD)))(state)
        assert state.status != ExecutionStatus.FAILED
        assert state.result["summary"].startswith("Likely rejected")
        assert state.result["prompt_version"] == REJECTION_ANALYSIS_PROMPT_VERSION

    def test_generation_without_message(self):
        state = GenerateNode(FakeLLM(content=json.dumps(_VALID_PAYLOAD)))(self._ready_state(None))
        assert state.status != ExecutionStatus.FAILED
        assert state.result is not None

    def test_llm_error_fails(self):
        state = GenerateNode(FakeLLM(error=RuntimeError("provider down")))(self._ready_state())
        assert state.status == ExecutionStatus.FAILED
        assert any("provider down" in e for e in state.errors)

    def test_schema_invalid_fails_clean(self):
        state = GenerateNode(FakeLLM(content=json.dumps({"summary": "x"})))(self._ready_state())
        assert state.status == ExecutionStatus.FAILED
        assert any("does not match the required format" in e for e in state.errors)

    def test_retries_once_then_succeeds(self):
        class FlakyLLM(FakeLLM):
            def __init__(self):
                super().__init__(content=json.dumps(_VALID_PAYLOAD))
                self._fail_first = True

            def generate_structured(self, prompt, schema=None, timeout=None):
                if self._fail_first:
                    self._fail_first = False
                    self.calls.append({"prompt": prompt, "schema": schema, "timeout": timeout})
                    raise RuntimeError("Failed to parse opencode JSON output\nRaw output: {truncated")
                return super().generate_structured(prompt, schema=schema, timeout=timeout)

        state = GenerateNode(FlakyLLM())(self._ready_state())
        assert state.status != ExecutionStatus.FAILED


# --------------------------------------------------------------------------- #
# PersistNode
# --------------------------------------------------------------------------- #


class TestPersistNode:
    def test_analysis_persisted_upserted_and_event_emitted(self):
        publisher = CollectingEventPublisher()
        rejection_repo = FakeRejectionRepo()
        state = _state()
        state.rejection_note = "We moved forward with others."
        state.result = dict(_VALID_PAYLOAD, prompt_version="1.0.0", schema_version="1.0.0")
        state = PersistNode(rejection_repo, domain_publisher=publisher)(state)

        assert state.status != ExecutionStatus.FAILED
        assert state.persisted_id == "rej-1"
        row = rejection_repo.rows[0]
        assert row["rejection_note"] == "We moved forward with others."
        assert row["cause_category"] == "skills_match"
        assert row["summary"].startswith("Likely rejected")
        assert row["generated_at"] is not None
        assert any(getattr(e, "event_type", "") == "application.rejection_analysis.generated" for e in publisher.events)

    def test_save_overwrites_previous_analysis(self):
        rejection_repo = FakeRejectionRepo()
        state = _state()
        state.result = dict(_VALID_PAYLOAD)
        PersistNode(rejection_repo, domain_publisher=CollectingEventPublisher())(state)
        state = _state()
        state.result = {**_VALID_PAYLOAD, "summary": "second"}
        node = PersistNode(rejection_repo, domain_publisher=CollectingEventPublisher())
        state = node(state)
        assert len(rejection_repo.rows) == 1
        assert rejection_repo.rows[0]["summary"] == "second"
        assert state.persisted_id == rejection_repo.rows[0]["id"]

    def test_no_result_fails(self):
        state = PersistNode(FakeRejectionRepo())(_state())
        assert state.status == ExecutionStatus.FAILED


# --------------------------------------------------------------------------- #
# Graph E2E
# --------------------------------------------------------------------------- #


class TestGraphE2E:
    def _graph_with_rejection_repo(self, llm=None, rejection_repo=None, application=None):
        rejection_repo = rejection_repo or FakeRejectionRepo()
        return RejectionAnalysisGraph(
            FakeApplicationRepo(application if application is not None else _application()),
            FakeJobService(_job()),
            FakeAnalysisRepo(_analysis()),
            FakeCompanyService(_company()),
            FakeIntelligenceRepo(_intelligence()),
            FakeProfileRepo(_profile()),
            FakeTimelineRepo(_timeline()),
            FakeNoteRepo(_notes()),
            rejection_repo,
            llm_service=llm or FakeLLM(content=json.dumps(_VALID_PAYLOAD)),
            event_publisher=RecordingEventPublisher(),
            domain_publisher=CollectingEventPublisher(),
        )

    def test_end_to_end(self):
        rejection_repo = FakeRejectionRepo()
        state = self._graph_with_rejection_repo(rejection_repo=rejection_repo).invoke(_state())
        assert state.status == ExecutionStatus.COMPLETED
        assert state.persisted_id == "rej-1"
        assert state.rejection_note == "We decided to move forward with other candidates."
        row = rejection_repo.rows[0]
        assert row["cause_category"] == "skills_match"
        assert row["payload"]["primary_cause"]["confidence"] == 0.6

    def test_end_to_end_without_message(self):
        state = self._graph_with_rejection_repo(
            application=_application(rejection_note=None)
        ).invoke(_state())
        assert state.status == ExecutionStatus.COMPLETED, state.errors
        assert state.rejection_note == ""

    def test_failure_routes_to_execution_failed(self):
        graph = RejectionAnalysisGraph(
            FakeApplicationRepo(_application()),
            FakeJobService(_job()),
            FakeAnalysisRepo(_analysis()),
            FakeCompanyService(_company()),
            FakeIntelligenceRepo(_intelligence()),
            FakeProfileRepo(_profile()),
            FakeTimelineRepo(_timeline()),
            FakeNoteRepo(_notes()),
            FakeRejectionRepo(),
            llm_service=FakeLLM(error=RuntimeError("boom")),
            event_publisher=RecordingEventPublisher(),
        )
        state = graph.invoke(_state())
        assert state.status == ExecutionStatus.FAILED
        assert state.persisted_id is None


# --------------------------------------------------------------------------- #
# Terminal nodes + progress dispatch
# --------------------------------------------------------------------------- #


class TestProgress:
    def test_progress_target_is_application(self):
        state = _state()
        assert progress_ops._target_type(state) == "application"
        assert progress_ops._target_id(state) == "app-1"

    def test_initial_progress_uses_application_tree(self):
        progress = progress_ops._build_initial_progress(_state())
        assert progress.id == "application_generation"
        assert [s.id for s in progress.steps] == ["load_context", "generate", "persist"]
