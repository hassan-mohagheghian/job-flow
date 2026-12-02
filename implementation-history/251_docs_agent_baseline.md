# Prompt 251 - Docs: introduce the test baseline for agents

## Objective

Define a repo-wide **test baseline** and make it a hard gate in the agent
workflow: every feature must keep the accumulated baseline green, and the
feature's own new tests join that baseline in the same change.

## Current State

- `AGENTS.md` has testing rules 18 (Docker-only tests) and the
  `## Development Workflow`, but no concept of an accumulated regression
  contract. Step 5 only says "run the relevant test suite".
- `docs/testing/` has `backend-testing.md`, `architecture-tests.md` and
  `tdd-strategy.md`; the latter documents host `pytest` commands that conflict
  with rule 18 and never mentions a baseline.
- `implementation-history/README.md` defines the prompt template but has no
  `## Baseline` section, so pre-existing failures/counts are recorded ad hoc.
- `README.md` `## Testing` lists host commands and `./start test`, with no
  baseline statement.
- There is no `docs/testing/baseline.md`.

## Changes

- Add `docs/testing/baseline.md`: definition (directory-defined suites), hard
  vs delta gates, commands, per-feature lifecycle, integrity rules (no
  skip/xfail/delete/weaken), and how the baseline is recorded.
- `AGENTS.md`: add Key Rule 19 (baseline gate), a `### Baseline gate` block in
  `## Testing`, and baseline steps in `## Development Workflow` (record before
  coding, extend on landing, full run before finishing).
- `implementation-history/README.md`: add `## Baseline` to the prompt template
  and baseline steps to the workflow.
- `docs/testing/tdd-strategy.md`: replace stale host commands with the Docker
  baseline commands and link the baseline doc.
- `README.md`: note the baseline gate and that agents run tests via
  `./scripts/docker-test.sh` (rule 18).

## Baseline

- Before: no test changes — documentation-only task.
- After: no test changes; baseline unchanged.
- Added to baseline: none.

## Testing Requirements

- Docs-only change: no test behavior changes.
- Verify every baseline command named in the new docs actually exists:
  `./scripts/docker-test.sh`, `./scripts/check-version.sh`, `uv run alembic heads`.
- Markdown-only; no Docker suite run required for this prompt.

## Constraints

- Respect AGENTS.md rules 13, 18 and the new rule 19.
- Do not duplicate the full testing guide in `AGENTS.md`; link
  `docs/testing/baseline.md`.
- Keep the existing rule numbering stable (append rule 19).
