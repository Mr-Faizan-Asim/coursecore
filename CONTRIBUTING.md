# Contributing

1. Create a branch from `main`.
2. `make install` (or `make dev` for the Docker workflow), then `pip install pre-commit && pre-commit install`.
3. Make your change with tests. Backend tests run against PostgreSQL; set `DATABASE_URL`.
4. `make lint && make test`.
5. Open a pull request. CI must be green: backend, frontend, infra lint and the Docker smoke test.

## Conventions

- **Backend:** business rules go in `services.py`, read helpers in `selectors.py`; views stay thin. Ruff enforces style (100 columns). Every model change ships with a migration (`makemigrations --check` runs in CI).
- **AI agents:** every node uses `@traced`, every LLM call has an offline fallback, and both paths are tested (see `apps/ai/tests/fakes.py`).
- **Frontend:** data access goes through hooks in `src/api/`; UI primitives live in `src/components/ui/`. Keep copy in plain, sentence-case language, and reserve the highlighter yellow for progress and "you are here".
- **Commits:** short imperative subject ("Add quiz retry limit"), with a body explaining *why* when it isn't obvious.
