# TDD Strategy

## Approach

The refactoring follows a **test-after** strategy for structural migration:

1. Verify existing tests pass (148 tests in `apps/backend/tests/`)
2. Move code into new structure
3. Verify tests still pass
4. Add new tests for new code (entities, value objects, use cases)

## Test Levels

### Unit Tests (Domain)

- Test entity creation and methods
- Test value object equality and behavior
- Test use case logic with mock repositories

### Integration Tests (Infrastructure)

- Test SQLAlchemy repository implementations
- Test database queries against PostgreSQL (test DB derived from `DATABASE_URL` with a `_test` suffix)

### API Tests (Presentation)

- Test FastAPI endpoints with TestClient
- Test request/response schemas

## Baseline

The accumulated suite is the **baseline** (`docs/testing/baseline.md`). Every
change must keep it green and add its own tests to it (AGENTS.md rule 19):

- Run the baseline before coding and record its state in the implementation
  prompt's `## Baseline` section.
- Write the new tests first (red), implement (green), then run the **full**
  baseline again — not only the touched tests.
- Never delete, skip, `xfail`, or weaken a baseline test to make a change pass.

## Running Tests

Tests run in Docker only (AGENTS.md rule 18):

```bash
# Backend pytest (all suites)
./scripts/docker-test.sh backend

# Frontend vitest (all suites)
./scripts/docker-test.sh frontend

# Full baseline: both suites in parallel
./scripts/docker-test.sh all
./scripts/check-version.sh
```

Frontend static checks (host is fine):

```bash
cd apps/frontend && npm run lint && npm run typecheck
```

## Test Fixtures

- `conftest.py` provides a PostgreSQL session (test DB derived from `DATABASE_URL`)
- `TestClient` for API endpoint testing
- `sa_session` for repository testing
