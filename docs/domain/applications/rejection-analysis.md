# Rejection Cause Analysis (Applications context)

## Purpose

When an application is marked **rejected**, the user may paste the rejection
message/note (usually a recruiter email). An AI workflow then analyzes **why
the application was most likely rejected** and gives **actionable preparation
hints** for the next application. The message is **optional** — the analysis
runs either way, grounded in the persisted Career Intelligence (job analysis,
company intelligence, candidate profile) plus the application's own history
(status timeline, activity notes).

## Data Model

Two pieces of storage live in the `application` schema
(`applications/infrastructure/models/application_model.py`):

1. **`application.applications.rejection_note`** (nullable text) — the raw,
   user-supplied rejection message on the application itself. Set/cleared via
   `PATCH /applications/{id}` (`ApplicationService.update`, which emits
   `ApplicationRejectionNoteUpdated`).
2. **`application.rejection_analyses`** — one **current** analysis per
   application (unique `application_id`, upserted on re-run):

| Column | Type | Notes |
| ------ | ---- | ----- |
| `id` | String(36) PK | |
| `application_id` | FK → `application.applications.id` | intra-context FK only (rule 15) |
| `payload` | Text (JSON) | validated `{summary, primary_cause, gaps, preparation_hints}` |
| `cause_category` | String (nullable) | denormalized primary-cause category for aggregation |
| `summary` | Text | one-line preview of the payload summary |
| `rejection_note` | Text | snapshot of the message at generation time (`""` if none) |
| `generated_at` | String (nullable) | when the analysis was generated |
| `created_at` / `updated_at` | Text | newest-first ordering for the insights feed (rule 7) |
| `user_id` | String(36) | owner scope |

Migration: `apps/alembic/application/versions/application_007_rejection_analysis.py`
(revision `application_007`, single Alembic head).

## Cause Taxonomy

`RejectionCause` (`applications/domain/entities/rejection_analysis.py`) is the
fixed taxonomy the LLM must classify into:

| Category | Label |
| -------- | ----- |
| `skills_match` | Skills not matching |
| `experience_level` | Experience level gap |
| `performance_at_interview` | Interview performance |
| `candidate_fit` | Profile-fit decision |
| `compensation_or_budget` | Compensation / budget |
| `visa_or_location` | Visa / location constraints |
| `availability_or_start_date` | Availability / start date |
| `process_or_volume` | High application volume |
| `posting_side` | Posting side (role filled / closed) |
| `unknown_or_unclear` | Not clearly communicated |

`unknown_or_unclear` exists so the analysis never has to invent a cause when
the signal is too weak; hints then focus on improving the demonstrable match.

## Workflow

`processing/application/workflows/rejection_analysis/` implements
`ExecutionType.REJECTION_ANALYSIS` and reuses the application intelligence
pipeline contract:

```mermaid
flowchart LR
    A[Application] --> LC[LoadContext]
    LC -->|state != failed| G[Generate]
    LC -->|app/job missing| EF[ExecutionFailed]
    G -->|valid payload| P[Persist]
    G -->|schema invalid / LLM error| EF
    P --> AR[ApplicationReady]
    P -->|persist error| EF
```

- **LoadContext** merges `build_application_context` (job, job skills, company,
  candidate — reused verbatim from the document-generation inputs so the
  grounding stays consistent) with the rejection sections
  (`rejection_analysis_inputs.py`): chronological status timeline, recent notes
  (newest 5), and the rejection message section that explicitly states when
  **none was provided** so the model reasons from signal and keeps its
  confidence low instead of inventing feedback.
- **Generate** — one `LLMService.generate_structured` call (rule 1) with a
  versioned prompt + strict output schema (`rejection_analysis_prompts.py`);
  the response is validated against `AnalysisOutput` /
  `rejection_analysis_validation.py` (category coerced to the taxonomy,
  confidence clamped to 0–1, lists truncated: evidence ≤ 3, gaps/hints ≤ 5) and
  retried once on truncation.
- **Persist** upserts the analysis row (snapshotting the optional message) and
  emits `RejectionAnalysisGenerated` through the Applications context
  publisher (in-memory collector — rule 16).
- Node ids (`load_context` / `generate` / `persist`) mirror the application
  intelligence workflow so `ApplicationWorkflowStepMapper` renders the same
  SSE step tree (`target_type="application"`).

## Read Side

- The analysis is returned embedded in the application detail
  (`rejection_analysis`) by the Applications API.
- `RejectionAnalysisService.insights()` aggregates the Dashboard payload:
  `rejected_total` / `analyzed_total` (rejected applications only),
  `top_causes` (counts grouped by category, labeled via the taxonomy), and
  `recent` (newest analyses enriched with title/company through the logical
  `job_id` reference — no FK across contexts, rule 15).

## Rules

- The rejection message is optional: the analysis must succeed without it
  (low confidence, signal-grounded).
- Career Intelligence is **consumed**, never re-analyzed.
- One current analysis per application — history is not kept; the latest
  run wins.

# Related Documents

- `docs/domain/applications/application.md`
- `docs/domain/applications/events.md`
- `docs/api/applications/README.md`
- `docs/ux/features/applications/rejection-analysis.md`
