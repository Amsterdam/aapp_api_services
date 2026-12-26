# Agent instructions

- This is a modular Django REST Framework backend. Treat each top-level service as a separate app; shared settings and utilities belong in `core/`.
- Keep changes focused and follow nearby patterns. Paginated endpoints must use `core/pagination.py`; address fields must use `core/serializers/address_serializers.py`.
- Fields for in-app `amsterdam://` destinations must reuse `AappDeeplinkValidator` from [core/validators.py](core/validators.py), as [Notification.deeplink](modules/models.py) does. A plain `CharField` does not validate deeplink format.
- Use the Python version declared in `pyproject.toml`. Install dependencies in the active virtual environment with `uv pip install -r requirements.txt`; add new packages to `pyproject.toml`. Use `make requirements` only for an intentional dependency upgrade and lockfile/requirements refresh.
- Run one service at a time: `SERVICE_NAME=<service> make dev`. Generate and apply migrations with `SERVICE_NAME=<service> make migrations` and `SERVICE_NAME=<service> make migrate`.
- Run tests with `make test`; target a service with `SERVICE_NAME=<service> make test` or test path with `SERVICE_NAME=<service> make run-test pytest <test-path>`.
- Use `make lintfix` to fix formatting
- Use the `clean-code` skill whenever writing or modifying code.
- Put general documentation in `.docs/` and service documentation in `.docs/services/`. Describe module purpose and business rules, not implementation details.

## Development and validation

- Never commit directly on `main`. Create or use a task branch before committing, including instruction-only and retrospective changes; changes return to `main` through a pull request, not a local merge or direct push. A branch name may be proposed; no fixed naming convention is required unless the task specifies one.
- Each service has its own settings and production Docker build. The Makefile selects settings through `SERVICE_NAME`; supported services are listed in `ALL_SERVICES`.
- Prefer the simplest complete, maintainable solution, not the fewest lines. Reuse nearby patterns and keep changes within the approved scope.
- Cover executable behavior changes with appropriate unit, integration, or contract tests and relevant edge cases. Follow existing test patterns; documentation-only changes do not require invented runtime tests.
- Use `SERVICE_NAME=<service> make run-test pytest <test-path>` to run focused tests, but do not treat its partial coverage percentage as the service-wide coverage result. Use `SERVICE_NAME=<service> make coverage` without a test-path selection for full-service coverage. For non-fixing lint use `SERVICE_NAME=<service> make lint`. Broaden validation only when shared-code effects or focused results warrant it.
- When using `SERVICE_NAME=<service> make run-test pytest <test-path>`, provide a file or directory path. Do not use pytest selectors such as file.py::Class::test_method: Make cannot parse the colons and fails before pytest runs.
- Report exact validation commands and results, including unavailable or failed checks. Never hide failures or weaken assertions to make checks pass. Fixing commands are not validation and must stay within the assigned scope and authorization.
- Generate `<service>/openapi-schema.yaml` with `SERVICE_NAME=<service> make spectacular`; it is ignored, not manually edited or committed. `SERVICE_NAME=<service> make openapi-diff` regenerates it and checks compatibility with the test API. Read-only validation must isolate generation outside the source checkout.
- Agent-specific permissions still apply: these commands do not authorize a read-only agent to modify files, install dependencies, migrate databases, or repair defects.
- If an endpoint has been edited, bruno requests should be updated as well. Use `SERVICE_NAME=<service> make bruno-sync` to make sure Bruno requests are updated according to the new OpenApi docs.

## Shared learning

- At the end of completed work or an explicit retrospective request, load the [retrospective skill](/.agents/skills/retrospective/SKILL.md). 
- Keep reusable lessons in shared repository instructions, not private memory. Wait until implementation/validation agents have stopped before editing.
