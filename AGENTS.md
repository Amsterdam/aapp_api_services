# Agent instructions

- This is a modular Django REST Framework backend. Treat each top-level service as a separate app; shared settings and utilities belong in `core/`.
- Keep changes focused and follow nearby patterns. Paginated endpoints must use `core/pagination.py`; address fields must use `core/serializers/address_serializers.py`.
- Use the Python version declared in `pyproject.toml`. Install dependencies with `make requirements`; add new packages to `pyproject.toml`.
- Run one service at a time: `SERVICE_NAME=<service> make dev`. Generate and apply migrations with `SERVICE_NAME=<service> make migrations` and `SERVICE_NAME=<service> make migrate`.
- Run tests with `make test`; target a service with `SERVICE_NAME=<service> make test` or test path with `SERVICE_NAME=<service> make run-test <test-path>`. 
- Use the `clean-code` skill whenever writing or modifying code.
- Put general documentation in `.docs/` and service documentation in `.docs/services/`. Describe module purpose and business rules, not implementation details.