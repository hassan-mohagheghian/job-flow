# Prompt 250 - UX: Job timeline apply icon + summary tooltip

## Objective

Replace the `(N apply)` text under each day's job count in the Jobs timeline
with a small apply icon, and make the row tooltip a concise summary showing both
the number of jobs and the number of applies.

## Current State

- `apps/frontend/src/features/jobs-v2/components/JobTimeline.tsx` renders each
  day row with the job `count` and a muted `({apply} apply)` line when
  `apply_count > 0`.
- Its tooltip is a sentence: `{apply} of {count} jobs added {day} have been
  applied to.` or `Nothing applied from {day} yet.`
- `apps/frontend/src/features/jobs-v2/components/JobTimeline.test.tsx` asserts
  the `(2 apply)` text and the sentence tooltips.
- `@phosphor-icons/react` is already used in `jobs-v2`; `PaperPlaneTilt` is the
  existing apply icon (`JobDetailDrawer.tsx`).
- Docs: `docs/ux/features/jobs/job-created-timeline.md` (anatomy + wireframe) and
  `docs/api/API.md` timeline section describe the `(N apply)` text.

## Changes

- `JobTimeline.tsx`: import `PaperPlaneTilt`; when `apply > 0`, render a
  `w-3 h-3 text-emerald-500` `PaperPlaneTilt` (`weight="fill"`,
  `aria-label="{apply} applied"`) instead of the parenthesized text.
- `JobTimeline.tsx`: tooltip content becomes the day name plus
  `{count} jobs · {apply} applied` (pluralized "job/jobs", always showing the
  applied number, including `0`).
- `JobTimeline.test.tsx`: replace the parenthesis assertion with an icon
  presence/absence assertion; replace the sentence tooltip assertions with the
  summary tooltip assertions (`3 jobs · 2 applied`, `5 jobs · 0 applied`).
- Update the wireframe + anatomy in `docs/ux/features/jobs/job-created-timeline.md`
  and the rendering note in `docs/api/API.md`.

## Testing Requirements

- `./scripts/docker-test.sh frontend` (AGENTS.md rule 18) — all `JobTimeline`
  tests pass.
- `cd apps/frontend && npm run lint && npm run typecheck`.

## Constraints

- Display-only change; no API/backend changes.
- Use the existing Phosphor icon set and shared `Tooltip` primitives.
- Respect AGENTS.md rules 3, 5, 13, and 18.
