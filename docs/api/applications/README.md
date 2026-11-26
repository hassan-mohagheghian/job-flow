# Applications API

## Purpose

The Applications API exposes the application record, its follow-ups, documents and
the AI roadmap entry point, and queues AI generation of the application artifacts.
It lives in the Applications bounded context router (`/api/applications`) —
per-context routers (AGENTS.md rule 10).

## Overview

| Method | Path | Description |
| ------ | ---- | ----------- |
| GET | `/api/applications/by-job/{job_id}` | Application for a job (404 when none). |
| GET | `/api/applications/status-distribution` | Current user's application-record counts by status (not the Dashboard chart). |
| GET | `/api/applications/rejection-insights` | Aggregated rejection-cause insights (Dashboard panel). |
| POST | `/api/applications` | Create an application for a job (default status `recommended`). |
| PATCH | `/api/applications/{application_id}` | Update `status` / `applied_at` / `rejection_note` (status change records a timeline node). |
| PATCH | `/api/applications/timeline/{timeline_id}` | Edit a status-timeline node's `changed_at`. |
| DELETE | `/api/applications/timeline/{timeline_id}` | Remove a status-timeline node (204). |
| POST | `/api/applications/{application_id}/follow-ups` | Add a follow-up. |
| PATCH | `/api/applications/follow-ups/{follow_up_id}` | Update a follow-up (date, note, completed). |
| DELETE | `/api/applications/follow-ups/{follow_up_id}` | Delete a follow-up (204). |
| POST | `/api/applications/{application_id}/roadmap/generate` | Queue roadmap generation (202). |
| POST | `/api/applications/{application_id}/documents/{document_type}/generate` | Queue document generation (202). |
| POST | `/api/applications/{application_id}/rejection-analysis/generate` | Queue the AI rejection-cause analysis (202). |
| PATCH | `/api/applications/documents/{document_id}` | Edit document content. |
| GET | `/api/applications/documents/{document_id}/pdf` | Download a document as a PDF (placeholders filled). |
| DELETE | `/api/applications/documents/{document_id}` | Delete a document. |

## Get Application by Job

`GET /api/applications/by-job/{job_id}`

Returns the full application detail: core fields (including the optional
`rejection_note`) + `status_timeline`, `follow_ups`, `documents`,
`rejection_analysis`. `404` when the job has no application.

`status_timeline` is an ordered list of status events, each
`{id, application_id, status, changed_at}` tracing the application lifecycle.

`rejection_analysis` is the current AI rejection-cause analysis (or `null`):
`{id, application_id, payload, cause_category, summary, rejection_note,
generated_at, created_at, updated_at}` where `payload` is the validated
`{summary, primary_cause{category,label,confidence,evidence}, gaps,
preparation_hints}` output (see [Rejection Cause Analysis](#rejection-cause-analysis)).

## Application Status Distribution

`GET /api/applications/status-distribution`

Returns the current user's application counts grouped by status. Only statuses
with a non-zero count are included, in the canonical lifecycle order
(`seen`, `preparing`, `ready_to_apply`, `applied`, `interview`, `offer`,
`accepted`, `rejected`, `withdrawn`, `expired`). `total` is the number of
applications across every status (including others not listed when the caller
filters them).

```json
{
  "items": [
    { "status": "applied", "count": 12 },
    { "status": "interview", "count": 4 },
    { "status": "offer", "count": 1 }
  ],
  "total": 17
}
```

Read-only, user-scoped aggregate of **application records**. The Dashboard
"Applications by status" doughnut now uses
`GET /api/jobs/tracking-status/distribution` instead, because its **Not applied**
slice must count every job without an application as well as the pre-application
statuses. This endpoint remains the count of application rows only and creates no
timeline events.

## Create Application

`POST /api/applications`  — body `{ "job_id": "..." }`

Creates the application with status `seen`; returns the full detail (201).
The pipeline allows at most one application per job.

## Update Application

`PATCH /api/applications/{application_id}` — body `{ "status"?, "applied_at"?,
"timeline_at"?, "rejection_note"? }`

Allows changing `status` (one of `seen`, `preparing`, `ready_to_apply`,
`applied`, `interview`, `offer`, `accepted`, `rejected`, `withdrawn`,
`expired`), `applied_at` (ISO date or `null` to
clear) and `rejection_note` (the optional raw rejection message — a trimmed
string, or `null`/`""` to clear). Changing `status` records a new timeline node
whose time defaults to **now**; pass `timeline_at` (ISO datetime) to override
it. The note is stored verbatim on the application and snapshotted onto the
analysis when it is generated.

## Status Timeline

- `PATCH /api/applications/timeline/{timeline_id}` — body `{ "changed_at"? }`,
  updates the node's recorded time.
- `DELETE /api/applications/timeline/{timeline_id}` — removes the node (204).

## Follow-ups

- `POST /api/applications/{id}/follow-ups` — body `{ "scheduled_at"?, "note"? }`,
  returns the follow-up (201).
- `PATCH /api/applications/follow-ups/{follow_up_id}` — body `{ "scheduled_at"?,
  "note"?, "completed"? }`, returns the follow-up.
- `DELETE /api/applications/follow-ups/{follow_up_id}` — 204.

## Generation Endpoints

Both generation endpoints create a `ProcessingExecution` targeting the application
and dispatch it to the queue immediately, returning **202**:

```
POST /api/applications/{id}/roadmap/generate
POST /api/applications/{id}/documents/{tailored_resume|cover_letter}/generate

Response 202: { "execution_id": "...", "status": "queued", "artifact": "..." }
```

Execution types: `roadmap_generation`, `application_resume`,
`application_cover_letter`, `rejection_analysis` (see `docs/ai/roadmap-generation.md`,
`docs/ai/application-intelligence.md` and
`docs/domain/applications/rejection-analysis.md`). Progress is streamed over SSE
(`/events/processing`, `target_type="application"`); the client refetches the
application detail on completion/failure.

The pipeline enforces **at most one active execution per application** — a second
generate while one is queued/running returns **409 Conflict**.

## Rejection Cause Analysis

The rejection message is **optional** user input: when the user marks an
application `rejected` they may paste the rejection email/note
(`rejection_note` on the application). The analysis runs either way — without a
message it reasons from the tracked context (job analysis, company
intelligence, candidate profile, timeline, notes) with low confidence.

- `POST /api/applications/{id}/rejection-analysis/generate` — queues the
  `rejection_analysis` execution (202, same GENERATION contract as documents,
  including the 409 one-active-execution rule).
- The workflow persists a single **current analysis** per application
  (re-runs overwrite it, `application.rejection_analyses`) and it is returned
  embedded in the application detail as `rejection_analysis`.
- `GET /api/applications/rejection-insights` — Dashboard aggregate:

```json
{
  "rejected_total": 3,
  "analyzed_total": 2,
  "top_causes": [{ "category": "skills_match", "label": "Skills not matching", "count": 2 }],
  "recent": [
    {
      "application_id": "...", "job_id": "...",
      "job_title": "Kafka Engineer", "company": "Tech Corp",
      "cause_category": "skills_match", "cause_label": "Skills not matching",
      "primary_cause_label": "Missing Kafka skill", "confidence": 0.6,
      "summary": "Likely rejected due to the missing Kafka skill.",
      "first_hint": "Build a Kafka portfolio project",
      "has_message": false, "generated_at": "..."
    }
  ]
}
```

`top_causes` counts only rejected applications with an analysis, grouped by
cause category (see the taxonomy in
`docs/domain/applications/rejection-analysis.md`); `recent` lists the newest
analyses enriched with the job title/company (logical reference — rule 15).

## Documents

- `PATCH /api/applications/documents/{document_id}` — body `{ "content": "..." }`
  (markdown); bumps the version.
- `GET /api/applications/documents/{document_id}/pdf` — renders the document's
  markdown to a PDF (`application/pdf`, `Content-Disposition: attachment`). The
  document's `{{token}}` placeholders are filled with the user's saved Placeholder
  values before rendering; unresolved tokens are left as-is.
- `DELETE /api/applications/documents/{document_id}` — `{ "status": "deleted" }`.

## Errors

| Code | Condition |
| ---- | --------- |
| 400 | Invalid document type, empty required fields. |
| 404 | Application / document / follow-up not found; no application for job. |
| 409 | A generation execution is already active for the application. |
| 422 | Validation error (e.g. empty `job_id`). |

## Job Delete Cascade

Deleting a job (`DELETE /api/jobs/{job_id}`) hard-deletes the application, its
follow-ups, documents and the application's generation executions (rule 8).

# Related Documents

- `docs/domain/applications/application.md`
- `docs/domain/applications/rejection-analysis.md`
- `docs/ai/application-intelligence.md`
- `docs/ai/roadmap-generation.md`
- `docs/ux/features/applications/workspace.md`
- `docs/ux/features/applications/rejection-analysis.md`
