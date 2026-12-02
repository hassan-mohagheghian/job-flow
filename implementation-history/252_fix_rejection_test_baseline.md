# Prompt 252 - Fix: restore the rejection-analysis tests to the green baseline

## Objective

Fix the three failing frontend tests left red by the rejection-cause-analysis
feature so the newly introduced baseline (AGENTS.md rule 19) is green again.

## Current State

- `./scripts/docker-test.sh frontend`: 869 passed, 3 failed (872 total).
- `src/features/job-application/components/RejectionSection.test.tsx` calls
  `waitFor` at lines 92 and 146 but imports only
  `render, screen, fireEvent` — `ReferenceError: waitFor is not defined`.
- `src/features/dashboard/components/RejectionInsightsPanel.test.tsx:60` uses
  `getByText('Skills not matching')`; the label renders twice (top-cause row and
  recent-analysis badge), so Testing Library throws "multiple elements found".
- `src/features/roadmaps/components/MyRoadmapsPage.test.tsx` re-runs
  `await import()` for the page modules inside every test; the first test pays
  the whole transform/import cost and flakes past the 20s timeout when the
  suites run in parallel (`Test timed out in 20000ms`).
- Product code is correct; only the tests are wrong.

## Baseline

- Before: frontend 869 passed, 3 failed; backend suite green.
- After: frontend 872 passed (97 files); backend suite green.
- Added to baseline: none (existing tests repaired, no new behavior).

## Changes

- `RejectionSection.test.tsx`: import `waitFor` from
  `@testing-library/react`.
- `RejectionInsightsPanel.test.tsx`: import `within`; scope the top-cause
  assertion to `screen.getByTestId('rejection-top-causes')` so the recent-badge
  duplicate no longer matches.
- `MyRoadmapsPage.test.tsx`: import `MyRoadmapsPage` and `RoadmapDetailPage`
  statically, define `roadmapApiMock` with `vi.hoisted`, and drop the seven
  per-test dynamic imports so the file no longer flakes under parallel load.

## Testing Requirements

- `./scripts/docker-test.sh frontend` — all 872 tests pass.
- `./scripts/docker-test.sh backend` — unchanged suite passes.
- `cd apps/frontend && npm run typecheck` — no errors in the three touched files.

## Constraints

- Do not weaken assertions or switch to `getAllByText`; keep the top-cause
  assertion scoped and exact.
- No product-code changes for a test-only defect.
- Respect AGENTS.md rules 18 and 19.
