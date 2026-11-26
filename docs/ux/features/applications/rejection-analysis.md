# Rejection Cause Analysis

## Purpose

When an application is marked **rejected**, the user can optionally paste the
rejection message/note (usually copied from a recruiter email). An AI analysis
then explains **why the application was most likely rejected** (primary cause,
confidence, evidence, gaps) and gives **actionable preparation hints** for the
next application. The message is **optional** — the analysis runs either way:
without a message it reasons from the tracked context (job analysis, company
intelligence, candidate profile, timeline, notes) and keeps its confidence low.

The analysis is surfaced in three places:

1. **Job Detail drawer** — a `Rejection` section (status = rejected).
2. **Application Workspace** (`/jobs/{job_id}/application`) — a `Rejection`
   section between Application and Roadmap (status = rejected).
3. **Dashboard** — a `Rejection insights` panel aggregating causes across the
   user's rejected applications (a dedicated Insights menu is deferred until
   this grows).

## Capture: optional rejection message on "rejected"

Both status selectors (`TrackingStatusSelect` in the drawer, the status select
in the workspace `ApplicationTracker`) intercept the `rejected` selection and
open a dialog **before** the status PATCH is sent. Confirming saves
`status: rejected` + the note (or `null` when left empty) and **auto-queues**
the rejection-cause analysis. Cancel aborts — the status stays unchanged.

```text
┌──────────────────────────────────────────────────────┐
│ Rejected                                          ✕ │
│                                                      │
│ Record the application as rejected. Optionally paste │
│ the rejection message (email / note) so the AI cause │
│ analysis knows what happened.                        │
│                                                      │
│ ┌──────────────────────────────────────────────────┐ │
│ │ Paste the rejection message or your own note     │ │
│ │ (optional)…                                      │ │
│ └──────────────────────────────────────────────────┘ │
│ A rejection-cause analysis with preparation hints    │
│ runs automatically. Press [Ctrl+Enter] to confirm.   │
│                                                      │
│                        [Cancel]  [Confirm rejection] │
└──────────────────────────────────────────────────────┘
```

```mermaid
flowchart TD
    A[User selects 'rejected'] --> B{Dialog open}
    B -->|Cancel| C[No change - status kept]
    B -->|Confirm with/without message| D["PATCH status=rejected + rejection_note"]
    D --> E[POST rejection-analysis/generate - 202]
    E --> F[SSE progress - analyzing…]
    F -->|completed| G[Section shows cause + hints]
    F -->|failed| H[Error toast + retry button]
```

**Validation:** the message is never required; Ctrl+Enter submits; Cancel
leaves everything untouched.

## Detail section: `RejectionSection`

Rendered only while the application status is `rejected`
(`JobRejectionSection` resolves the application by job id for the drawer).

### States

```text
┌────────────────────────────────────────────────────────────────────┐
│ REJECTION                                                          │
│ REJECTION MESSAGE (OPTIONAL)                        [Add message]  │
│ No rejection message saved — paste it for a sharper cause analysis.│
│ No cause analysis yet.                                             │
│ Run it to learn the likely cause and get preparation hints.        │
│                                          [✦ Analyze cause]         │
└────────────────────────────────────────────────────────────────────┘
  (status = rejected, no note, no analysis yet)

┌────────────────────────────────────────────────────────────────────┐
│ REJECTION                                                          │
│ REJECTION MESSAGE (OPTIONAL)                       [Edit message]  │
│ "We decided to move forward with other candidates."                │
│ ◎ Analyzing the rejection cause… (Generating)                      │
└────────────────────────────────────────────────────────────────────┘
  (SSE running — spinner; Analyze/Re-analyze hidden while running)

┌────────────────────────────────────────────────────────────────────┐
│ REJECTION                                                          │
│ REJECTION MESSAGE (OPTIONAL)                       [Edit message]  │
│ "We decided to move forward with other candidates."                │
│ [Skills not matching] Confidence 60% · analyzed 2026-10-30         │
│ Likely rejected due to the missing Kafka skill.         [Re-analyze]│
│ EVIDENCE                                                           │
│ • No Kafka in profile                                              │
│ • Job requires Kafka                                               │
│ LIKELY GAPS                                                        │
│ • Kafka                                                            │
│ • Streaming pipelines                                              │
│ 💡 PREPARATION HINTS                                               │
│ 1. Build a Kafka portfolio project                                 │
│ 2. Quantify pipeline throughput                                    │
└────────────────────────────────────────────────────────────────────┘
  (analysis ready — evidence/gaps/hints lists, badge + confidence;
   unknown_or_unclear shows the "not clearly communicated" hint line)

┌────────────────────────────────────────────────────────────────────┐
│ REJECTION                                                          │
│ Row-failed toast → error state via generation.status = failed      │
│ "Rejection analysis failed" + [✦ Analyze cause] retry              │
└────────────────────────────────────────────────────────────────────┘
```

### Actions

| Action | Behavior |
| ------ | -------- |
| Add / Edit message | Opens `RejectionNoteDialog` prefilled with the saved note; saves via `PATCH /applications/{id}` (`rejection_note`, `null`/empty clears). |
| Analyze cause / Re-analyze | `POST /applications/{id}/rejection-analysis/generate` (202); progress via the existing application SSE subscription; the section refetches the application detail when the analysis completes. |
| Confirm rejection (dialog) | PATCH status + note, auto-queue the analysis, toast "Marked as rejected — cause analysis queued". |

## Drawer integration

```text
┌─────────────────────── Job Detail Drawer ───────────────────────────┐
│ … Recommendation card …                                             │
│ ┌──────────────────────────────────────────────────────────────┐    │
│ │ REJECTION                                                    │    │
│ │ (same RejectionSection content as the workspace)             │    │
│ └──────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────┘
  (only when tracking_status = rejected; omitted otherwise)
```

## Dashboard: `Rejection insights` panel

```text
┌────────────────────────────────────────────────────────────────────┐
│ Rejection insights                         3 rejected · 2 analyzed │
│ Skills not matching        ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓  2        │
│ ┌──────────────────────────────────────────────────────────────┐   │
│ │ Kafka Engineer · Tech Corp      [Skills not matching]        │   │
│ │ Missing Kafka skill                                          │   │
│ │ Likely rejected due to the missing Kafka skill.              │   │
│ │ 💡 Build a Kafka portfolio project                            │   │
│ └──────────────────────────────────────────────────────────────┘   │
│ 1 of 3 rejected applications have no cause analysis yet — run it   │
│ from the application's Rejection section.                          │
└────────────────────────────────────────────────────────────────────┘
  (empty → "No rejected applications yet …"; error → message + Retry;
   loading → spinner)
```

## Data Sources

| Data | Source |
| ---- | ------ |
| Application + rejection note + analysis | `GET /api/applications/by-job/{id}` (`rejection_note`, `rejection_analysis`) |
| Save message | `PATCH /api/applications/{id}` (`rejection_note`) |
| Queue analysis | `POST /api/applications/{id}/rejection-analysis/generate` (202) |
| Dashboard aggregate | `GET /api/applications/rejection-insights` |
| Progress | SSE `/events/processing` (`target_type="application"`, steps Load Context → Generate → Persist) |

# Related Documents

- `docs/domain/applications/rejection-analysis.md`
- `docs/api/applications/README.md`
- `docs/ux/features/applications/workspace.md`
- `docs/ux/features/jobs/tracking.md`
- `docs/ux/features/dashboard/page.md`
