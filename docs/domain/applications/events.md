# Application Domain Events (EDD Catalog)

## Purpose

This document is the catalog for domain events emitted by the **Applications**
bounded context. It describes each event's trigger, payload, when it fires and who
may consume it.

Domain events are immutable facts (dataclasses extending
`shared.domain.domain_event.DomainEvent`) defined in
`apps/backend/applications/domain/events.py`.

## EDD Approach (Incremental)

Per AGENTS.md rule 16, event-driven design is **incremental**:

- Events are **always defined, emitted and documented** — documenting an event is
  non-negotiable even if nothing consumes it yet.
- Services emit events through the context's event publisher port
  (`applications/domain/event_publisher.py`); the default implementation is an
  **in-memory collector** — **no Redis, no SSE, no outbox**.
- Event emission is **best-effort** and never changes business behavior; tests assert
  emitted events via the collector.
- A real transport is wired to the port in a **dedicated later phase**.

### Event flow (current — in-memory)

```mermaid
flowchart LR
    A[ApplicationService / StatusEventService / FollowUpService / DocumentService / workflow PersistNode] -->|emit| P[ApplicationEventPublisher port]
    P -->|default| C[InMemoryEventCollector]
    C -->|read / assert| T[Tests + callers]
    P -.->|future transport phase| R[(Redis / Outbox / SSE)]
```

## Event Catalog

### `application.created`

- **Event**: `ApplicationCreated`
- **Trigger**: `ApplicationService.create` persists a new application.
- **Payload**: `application_id`, `job_id`.
- **Fires when**: an application is created for a job (status defaults to `recommended`).
- **Consumers**: none yet (documented for future sync/analytics).

### `application.updated`

- **Event**: `ApplicationUpdated`
- **Trigger**: `ApplicationService.update` changes `status` or `applied_at`.
- **Payload**: `application_id`, `job_id`, `status`.
- **Fires when**: the tracker updates the application core.
- **Consumers**: none yet.

### `application.status.changed`

- **Event**: `ApplicationStatusChanged`
- **Trigger**: `ApplicationService.update` records a new timeline node, or
  `StatusEventService.update_changed_at` edits a node's `changed_at`.
- **Payload**: `application_id`, `status`, `changed_at`.
- **Fires when**: the application enters a new status (time defaults to now, or
  the user-supplied `timeline_at`), or a recorded time is corrected.
- **Consumers**: none yet.

### `application.status.removed`

- **Event**: `ApplicationStatusRemoved`
- **Trigger**: `StatusEventService.delete` removes a timeline node.
- **Payload**: `application_id`, `status`.
- **Fires when**: the user deletes a status-timeline entry from the tracker.
- **Consumers**: none yet.

### `application.follow_up.added`

- **Event**: `ApplicationFollowUpAdded`
- **Trigger**: `FollowUpService.add`.
- **Payload**: `application_id`, `follow_up_id`, `scheduled_at`.
- **Consumers**: none yet.

### `application.follow_up.updated`

- **Event**: `ApplicationFollowUpUpdated`
- **Trigger**: `FollowUpService.update` (date, note, completion).
- **Payload**: `application_id`, `follow_up_id`, `completed`.
- **Consumers**: none yet.

### `application.follow_up.deleted`

- **Event**: `ApplicationFollowUpDeleted`
- **Trigger**: `FollowUpService.delete`.
- **Payload**: `application_id`, `follow_up_id`.
- **Consumers**: none yet.

### `application.note.added`

- **Event**: `ApplicationNoteAdded`
- **Trigger**: `NoteService.add`.
- **Payload**: `application_id`, `note_id`.
- **Fires when**: the user adds a free-text activity note to the application.
- **Consumers**: none yet.

### `application.note.deleted`

- **Event**: `ApplicationNoteDeleted`
- **Trigger**: `NoteService.delete`.
- **Payload**: `application_id`, `note_id`.
- **Fires when**: the user deletes an application note.
- **Consumers**: none yet.

### `application.rejection_note.updated`

- **Event**: `ApplicationRejectionNoteUpdated`
- **Trigger**: `ApplicationService.update` saves or clears the optional
  `rejection_note` (the raw rejection message, usually pasted from an email).
- **Payload**: `application_id`.
- **Fires when**: the stored note differs from the previous value (empty/None
  clears it).
- **Consumers**: none yet (a future consumer could auto-queue the analysis).

### `application.rejection_analysis.generated`

- **Event**: `RejectionAnalysisGenerated`
- **Trigger**: the `rejection_analysis` workflow's Persist node upserts the
  current analysis (`application.rejection_analyses`).
- **Payload**: `application_id`, `analysis_id`, `cause_category`.
- **Fires when**: an AI rejection-cause analysis is generated (one current
  analysis per application; re-runs overwrite).
- **Consumers**: none yet.

### `application.document.generated`

- **Event**: `ApplicationDocumentGenerated`
- **Trigger**: the AI workflow persist node writes a new document version.
- **Payload**: `application_id`, `document_id`, `document_type`, `version`.
- **Consumers**: none yet.

### `application.document.updated`

- **Event**: `ApplicationDocumentUpdated`
- **Trigger**: `DocumentService.update_content` (user edit).
- **Payload**: `application_id`, `document_id`, `document_type`, `version`.
- **Consumers**: none yet.

### `application.document.deleted`

- **Event**: `ApplicationDocumentDeleted`
- **Trigger**: `DocumentService.delete`.
- **Payload**: `application_id`, `document_id`, `document_type`.
- **Consumers**: none yet.

## Emission Rules

- Events are emitted by the service/workflow node that performs the state change —
  never by callers (rule 16b).
- Emission is best-effort: a collector failure must not fail the business operation
  (rule 16c).
- Tests assert emitted events through the collector (rule 16d).

# Related Documents

- `docs/domain/applications/application.md`
- `docs/ai/application-intelligence.md`
