# Test Baseline

## What the baseline is

The baseline is the repo's **accumulated regression contract**. Every test that
has ever shipped stays green; every new feature adds its own tests to it. A
change is complete only when:

1. the pre-existing baseline still passes, and
2. the new feature's tests pass and become part of the baseline.

The baseline is **directory-defined**, not a hand-maintained list: it is every
test collected from the paths below. A new test file joins the baseline as soon
as it is committed — there is nothing to register.

## Baseline suites

| Gate | Check | Command | Pass condition |
| ---- | ----- | ------- | -------------- |
| Hard | Backend pytest | `./scripts/docker-test.sh backend` | 100% pass |
| Hard | Frontend vitest | `./scripts/docker-test.sh frontend` | 100% pass |
| Hard | Version sync | `./scripts/check-version.sh` | exit 0 |
| Hard (schema changes) | Alembic graph + fresh DB | `uv run alembic heads` / `uv run alembic upgrade head` | exactly one head; clean upgrade from empty DB |
| Delta | Frontend lint + typecheck | `cd apps/frontend && npm run lint && npm run typecheck` | no new findings vs the recorded pre-change state |
| Docs | UX / API / domain docs | — | rule 13 satisfied (wireframes, index, DESIGN) |

Run the full hard gate with:

```bash
./scripts/docker-test.sh all
./scripts/check-version.sh
```

Tests run in Docker only (AGENTS.md rule 18). `npm run lint` / `npm run
typecheck` are static checks and may run on the host.

## Per-feature lifecycle

1. **Start — measure.** Run the baseline before writing code. Record the result
   in the implementation prompt's `## Baseline` section: either green, or the
   exact pre-existing failures and counts (e.g. "frontend typecheck: 40
   pre-existing errors").
2. **Red.** Add or update the tests that describe the new behavior. Confirm they
   fail for the expected reason.
3. **Green.** Implement the minimal change that makes them pass.
4. **Close — extend.** Re-run the *full* baseline plus the new tests. Both must
   be green. The new test files are now baseline (whole-directory collection);
   list them under `## Baseline` in the prompt.
5. **Intentional behavior change.** If a baseline test must change, change it in
   the same commit, state why in `## Baseline`, and update the matching docs. A
   test change without a documented behavior change is a regression.

> **Docs-only changes** add no tests and do not require a full baseline run;
> record `Baseline: no test changes` in the prompt. Any change that touches
> executable code, tests, schemas, or config must run the baseline.

## Integrity rules

- **Never** delete, skip, `xfail`, `.only`, or weaken an assertion to make the
  baseline pass. Fix the code, not the test.
- **Never** leave a red baseline for a follow-up task. A red baseline blocks
  every feature that comes after it.
- A flaky test is a baseline defect: fix it, or quarantine it with a follow-up
  prompt number and an explicit owner — never silently retry or ignore it.
- Do not shrink coverage by deleting tests. Deleting behavior requires deleting
  its test in the same change, with docs and prompt justification.
- Pre-existing failures may be carried forward only when they are recorded in
  `## Baseline` and unchanged by the task; they still block a release.

## Recording the baseline

Add this section to every implementation prompt (after `## Current State`):

```markdown
## Baseline

- Before: backend 1145 passed; frontend 297 passed; typecheck 40 pre-existing.
- After: backend 1147 passed; frontend 300 passed; typecheck 40 pre-existing.
- Added to baseline: `apps/backend/tests/jobs/test_x.py`,
  `apps/frontend/src/features/jobs/__tests__/X.test.tsx`.
```

## Enforcement

- `AGENTS.md` rule 19 and the `## Development Workflow`.
- `implementation-history/README.md` prompt template.
- CI: `.github/workflows/ci.yml` runs backend pytest, frontend vitest and
  `./scripts/check-version.sh` on every push/PR.
- Review: a change that does not record `## Baseline` or leaves the baseline red
  is not merge-ready.
