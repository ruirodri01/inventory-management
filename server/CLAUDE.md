# CLAUDE.md - Server

Backend-specific rules. Commands and the endpoint list are in the root `CLAUDE.md`.

## Conventions

- **Layout**: routes, Pydantic models and filter helpers are all in `main.py`; data loading is in `mock_data.py`.
- **Filtering**: reuse `apply_filters()` (warehouse, category, status) and `filter_by_month()` (matches on `order_date`). Missing or `'all'` values mean no filtering. Category and status match case-insensitively; warehouse is exact.
- **Models**: list and item endpoints for inventory, orders, demand and backlog declare a `response_model`. When JSON fields change, update the model too, or the new fields are dropped from responses.
- **Data**: loaded once at startup and shared in memory, so don't mutate it while filtering. Restart after editing `data/*.json`.
- **Errors**: raise `HTTPException(status_code=404, ...)` for unknown IDs.
- **Tests**: add them in `tests/backend/` using the `client` fixture from `conftest.py`, then run `uv run pytest ../tests/backend` from this directory.
- **Scope**: local demo only. There is no authentication, and CORS allows all origins.
