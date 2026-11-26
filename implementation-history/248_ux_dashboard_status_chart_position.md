# Prompt 248 - Put the Dashboard "Applications by status" chart first

## Objective

Swap the Dashboard panel positions of "Listings by source" and
"Applications by status" so the application-status doughnut is the first
chart row (top-left), and the source distribution moves to the second row.

## Current State

- `apps/frontend/src/features/dashboard/components/DashboardPage.tsx:72-146`
  renders the chart grid in DOM order: `distribution-panel` (row 1 left),
  `recommendation-panel` (row 1 right), `application-status-panel` (row 2
  left), `SourcesTable` (row 2 right).
- Wireframes show the same order: `docs/ux/features/dashboard/page.md` (layout
  tree `:30-44`, wireframe `:48-82`) and `docs/ux/DESIGN.md:908-925`.
- Panel order is rendered purely by section order in
  `DashboardPage.tsx` — no state or logic involved.

## Changes

1. `DashboardPage.tsx` — move the `application-status-panel` section above the
   `distribution-panel` section. New grid order:
   `application-status-panel` | `recommendation-panel` |
   `distribution-panel` | `SourcesTable`. No prop or behavior changes.
2. Test `apps/frontend/src/features/dashboard/components/Dashboard.test.tsx`
   - Extend the `DashboardPage` render test to assert the DOM panel order:
     `application-status-panel` before `distribution-panel`, i.e.
     `[application-status, recommendation, distribution]`.
3. Docs
   - `docs/ux/features/dashboard/page.md`: layout tree + wireframe swap,
     update the "Third doughnut" wording.
   - `docs/ux/DESIGN.md`: Dashboard wireframe swap.
   - `docs/ux/README.md`: current-focus ordering mention
     (application-status/recommendation/source).

## Testing Requirements

- `./scripts/docker-test.sh frontend` (AGENTS.md rule 18).

## Constraints

- Frontend-only layout change; no API, schema, migration or event changes.
- Keep all panel content, states (loading/error/empty/retry) untouched.
- Respect AGENTS.md 13 (wireframe docs), 17, 18.
