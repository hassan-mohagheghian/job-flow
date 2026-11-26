# Prompt 249 - Feature: Rejection Cause Analysis (cause + preparation hints)

## Objective

When an application is marked **rejected**, let the user optionally paste the
rejection message/note (usually a recruiter email) and run an AI analysis that
explains **why the application was likely rejected** and gives **actionable
preparation hints** for the next application. The message is **optional** — the
analysis runs either way, grounded in Career Intelligence (job analysis, company
intelligence, candidate profile) plus the application timeline and notes.

Surfaces:

- **Capture**: marking a status as `rejected` (in the Job Detail drawer's
  Tracking select and in the Application Workspace tracker) opens an optional
  "rejection message" dialog before the status PATCH is sent.
- **Details**: the raw message + the analysis (primary cause, confidence,
  evidence, gaps, preparation hints) shown in the Job Detail drawer and in the
  Application Workspace as a new **Rejection** section.
- **Aggregation**: a **Rejection Insights** panel on the Dashboard (where the
  funnel/status metrics already live — a dedicated Insights menu is deferred
  until this grows).

## Current State

- Applications context (`apps/backend/applications/`) owns `application`
  schema; `ApplicationService.update()` applies status changes + timeline
  events + `ApplicationStatusChanged` events. `rejection_note` does not exist.
- Application artifact generation pipeline exists end to end:
  `ExecutionType` (`processing/domain/enums.py`) → `_dispatch()` helper in
  `applications_router.py` → runner branch
  (`processing/infrastructure/runner/execution_runner.py::_run_workflow`) →
  graph builder (`processing/infrastructure/workflow/assembly.py`) →
  `ApplicationIntelligenceGraph` (LoadContext → Generate → Persist → Ready |
  Failed) with prompts/validation/inputs modules and SSE progress via
  `progress_ops` + `ApplicationWorkflowStepMapper` (node ids: load_context /
  generate / persist; target_type "application").
- Frontend: rejection status is set in `TrackingStatusSelect.tsx` (drawer +
  edit drawer) and `ApplicationTracker.tsx` (workspace) via
  `useUpdateApplicationMutation`; live generation progress via
  `useApplicationGeneration` (SSE). Dashboard: `features/dashboard/`.

## Implementation Steps

1. **Migration first**: model `RejectionAnalysisModel` →
   `application.rejection_analyses` (`id`, `application_id` FK intra-context +
   unique index, `payload` Text JSON, `cause_category` String nullable,
   `summary` Text, `rejection_note` Text snapshot, `generated_at`, timestamps,
   `user_id`) + nullable `rejection_note` column on
   `application.applications`. Generate with
   `uv run alembic revision --autogenerate -m "add rejection analysis"`
   (ALEMBIC_TARGET_SCHEMA=application), tune + rename to
   `application_007_rejection_analysis.py`, idempotent guards, verify
   `heads` single-head + upgrade/downgrade round-trip (rule 14). FK within
   `application` schema only (rule 15).
2. **Domain**: `RejectionAnalysis` entity + `RejectionCause` taxonomy
   (fixed category set + labels) in `applications/domain/entities/`; port
   `IRejectionAnalysisRepository`; events `ApplicationRejectionNoteUpdated`
   + `RejectionAnalysisGenerated` (rule 16, documented in the events catalog —
   no pub/sub).
3. **Repositories**: `SQLAlchemyRejectionAnalysisRepository` —
   `get_by_application_id`, `save` (upsert, one current analysis per
   application), `rejection_insights(user_id)` (rejected_total,
   analyzed_total, top_causes counts grouped by category,
   recent analysed items) joining `application.applications` intra-context.
4. **ApplicationService.update**: accepts optional `rejection_note`
   (trimmed; falsy → cleared) alongside status; emits
   `ApplicationRejectionNoteUpdated`.
5. **Processing**: `ExecutionType.REJECTION_ANALYSIS`; new workflow
   `processing/application/workflows/rejection_analysis/` mirroring
   application_intelligence (same node ids so `progress_ops` +
   `ApplicationWorkflowStepMapper` render the same step tree):
   - `rejection_analysis_state.py` (`RejectionAnalysisState`)
   - `rejection_analysis_inputs.py` (application timeline / notes /
     rejection message sections)
   - `rejection_analysis_prompts.py` (strict output JSON schema: summary,
     primary_cause{category,label,confidence,evidence}, gaps,
     preparation_hints)
   - `rejection_analysis_validation.py` (mirrored Pydantic models)
   - nodes LoadContext / Generate / Persist (upsert via analysis repo,
     emits `RejectionAnalysisGenerated` through the Applications context
     collector) + terminal nodes; `build_rejection_analysis_graph` in
     `assembly.py`; runner branch in `execution_runner.py`.
6. **API** (`applications_router.py`, rule 10):
   - `POST /{application_id}/rejection-analysis/generate` → 202
     `GenerateResponse(artifact="rejection_analysis")` (mirrors `_dispatch`).
   - `GET /rejection-insights` → rejected_total / analyzed_total /
     top_causes / recent (job titles enriched via the logical job reference,
     same pattern as jobs router reading the applications repo).
   - `ApplicationDetailResponse` extends with `rejection_note` +
     `rejection_analysis` (all detail builders).
7. **Providers**: `get_rejection_analysis_repo`, `get_rejection_analysis_service`;
   lazy infrastructure export.
8. **Frontend entity**: `entities/application/types.ts` (`RejectionAnalysis`,
   `RejectionInsights`, `rejection_note`/`rejection_analysis` on
   `ApplicationDetail`, `UpdateApplicationInput`), `api.ts` +
   `useGenerateRejectionAnalysisMutation` / `useRejectionInsightsQuery`.
9. **Frontend capture**: `RejectionNoteDialog` (optional textarea, Ctrl+Enter
   submits, mirrors `DismissDialog`) opened when the user picks `rejected` in
   `TrackingStatusSelect` and `ApplicationTracker`; both selectors share the
   `useRejectApplicationFlow` hook
   (`features/job-application/hooks/useRejectApplicationFlow.ts`) which PATCHes
   status + note (`message || null` so empty clears) and auto-queues the
   analysis; Cancel aborts — no PATCH happens until the dialog confirms.
10. **Frontend details**: `RejectionSection` (message, primary cause +
    confidence, evidence, gaps, preparation hints, Analyze / Re-analyze with
    SSE progress via `useApplicationGeneration`) rendered in the Application
    Workspace (new section, only when `status === 'rejected'`); thin
    `JobRejectionSection({jobId})` wrapper (fetches the application by job)
    rendered in `JobDetailDrawer` when `tracking_status === 'rejected'`.
11. **Dashboard**: `RejectionInsightsPanel` (counts, top causes bars, recent
    analyses) wired into `DashboardPage`.

## Testing

- Backend: `tests/applications/domain/test_application_services.py`
  (rejection_note semantics + events);
  `tests/applications/presentation/api/test_applications_router.py`
  (generate dispatch, insights payload + rejected-only aggregation, detail
  enrichment, note update/clear);
  `tests/processing/application/test_rejection_analysis.py` mirroring
  `test_application_intelligence.py` (inputs/prompts/validation/nodes/graph,
  E2E with and without a message).
- Frontend: `RejectionNoteDialog.test.tsx`, `TrackingStatusSelect` reject
  flow (confirm saves note + analysis / cancel / already-rejected path),
  `ApplicationTracker` reject flow, `RejectionSection.test.tsx` (empty,
  running, analyzed, unknown-cause, note edit),
  `RejectionInsightsPanel.test.tsx` (data, empty, error + retry),
  `ApplicationWorkspace` rejection-section visibility test.
- Run `./scripts/docker-test.sh all` (rule 18) + `npm run lint` /
  `npm run typecheck` (changed files clean; pre-existing repo debt excluded).

## Constraints

- The rejection message is **optional**: analysis must succeed with no
  message (context-grounded).
- Reuse Career Intelligence — never re-analyze job/company/user (EDD rule).
- All AI calls via `LLMService.generate_structured` (rule 1); ORM only
  (rule 2); per-context router (rule 10); structlog (rule 11); events defined
  + documented, pub/sub deferred (rule 16); newest-first lists (rule 7).
- SSE envelopes carry no artifact discriminator, so `RejectionSection` gates
  its progress/toasts on analyses queued by the section itself
  (`queuedRef`); dialog-initiated runs still refetch via query invalidation.
- Docs: `docs/ux/features/applications/rejection-analysis.md` (ASCII wireframe
  + Mermaid), `docs/ux/features/dashboard/page.md`, `docs/ux/features/jobs/tracking.md`,
  `docs/ux/features/applications/workspace.md`, `docs/ux/README.md` +
  `DESIGN.md`, `docs/domain/applications/rejection-analysis.md` (new),
  `docs/domain/applications/events.md`, `docs/domain/applications/application.md`,
  `docs/api/applications/README.md`, `docs/api/API.md`, this prompt.
  Code/tests/docs never drift.
