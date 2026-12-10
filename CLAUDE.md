# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Factory Inventory Management System Demo with GitHub integration - Full-stack application with Vue 3 frontend, Python FastAPI backend, and in-memory mock data (no database).

> ⚠️ **This repository and any fork you create are PUBLIC.** Do not commit credentials, internal hostnames, or private registry URLs. `client/.npmrc` pins the public npm registry and `client/package-lock.json` is gitignored to prevent locally-configured registries from leaking into commits — leave both in place.

# Always document non-obvious logic changes with comments

## Critical Tool Usage Rules

### Subagents
Use the Task tool with these specialized subagents for appropriate tasks:

- **vue-expert**: Use for Vue 3 frontend features, UI components, styling, and client-side functionality
  - Examples: Creating components, fixing reactivity issues, performance optimization, complex state management
  - **MANDATORY RULE: ANY time you need to create or significantly modify a .vue file, you MUST delegate to vue-expert**
- **code-reviewer**: Use after writing significant code to review quality and best practices
- **Explore**: Use for understanding codebase structure, searching for patterns, or answering questions about how components work
- **general-purpose**: Use for complex multi-step tasks or when other agents don't fit

### Skills
- **backend-api-test** skill: Use when writing or modifying tests in `tests/backend` directory with pytest and FastAPI TestClient

### MCP Tools
- **ALWAYS use GitHub MCP tools** (`mcp__github__*`) for ALL GitHub operations
  - Exception: Local branches only - use `git checkout -b` instead of `mcp__github__create_branch`
  - If the GitHub MCP server is unavailable, use the `gh` CLI
- **ALWAYS use Playwright MCP tools** (`mcp__playwright__*`) for browser testing
  - Test against: `http://localhost:3000` (frontend), `http://localhost:8001` (API)
  - If the Playwright MCP server is unavailable, say so rather than reporting the UI as tested

## Commands

```bash
# Backend (port 8001, API docs at /docs)
cd server
uv run python main.py

# Frontend (port 3000)
cd client
npm install && npm run dev
npm run build                   # production build to client/dist/

# Backend tests (run from server/, where the venv with pytest lives)
cd server
uv run pytest ../tests/backend                                   # all
uv run pytest ../tests/backend/test_inventory.py                 # one file
uv run pytest ../tests/backend/test_inventory.py -k <test_name>  # one test
```

No linter or frontend tests are configured. `scripts/start.sh` and `scripts/stop.sh` are macOS/Linux only; on Windows use the commands above.

## Architecture

**Data flow**: `FilterBar.vue` → `useFilters` → view → `client/src/api.js` → FastAPI (`server/main.py`) → in-memory filtering → Pydantic validation → computed properties

- **Filters**: 4 filters (Time Period, Location, Category, Order Status). Their state is a module-level singleton in `client/src/composables/useFilters.js`. Each view `watch`es only the refs it cares about and refetches.
- **UI names differ from API params**: Location → `warehouse`, Time Period → `month` (`YYYY-MM` or `Q1-2025`; quarters are hardcoded in `QUARTER_MAP`).
- **Reactivity**: raw data in refs (`allOrders`, `inventoryItems`), derived data in computed properties.
- **i18n** is custom (`composables/useI18n.js`, `locales/en.js` and `ja.js`). New UI strings need both locales. The locale also sets the currency (`ja` → JPY at a fixed rate in `utils/currency.js`).
- **Data**: JSON files in `server/data/` are loaded once by `server/mock_data.py` at startup. Restart the backend after editing them.
- **Component style**: views use `export default { setup() }`; several components use `<script setup>`. Match the file you are editing.

## API Endpoints
- `GET /api/inventory`, `/api/inventory/{id}` - List filters: warehouse, category
- `GET /api/orders`, `/api/orders/{id}` - List filters: warehouse, category, status, month
- `GET /api/dashboard/summary` - All filters (except `total_backlog_items`, which ignores them)
- `GET /api/demand`, `/api/backlog` - No filters
- `GET /api/spending/*` - summary, monthly, categories, transactions. No filters
- `GET /api/reports/quarterly`, `/api/reports/monthly-trends` - No filters

## Known Gaps
- `api.js` has task and purchase-order methods with no matching routes in `server/main.py`
- `views/Backlog.vue` exists but has no route in `client/src/main.js`
- `views/Reports.vue` calls axios with hardcoded URLs (bypasses `api.js`) and doesn't use the global filters or i18n
- `tests/README.md` is out of date (for example, it lists a `test_orders.py` that doesn't exist)

## Common Issues
1. Use unique keys in v-for (not `index`) - use `sku`, `month`, etc.
2. Validate dates before `.getMonth()` calls
3. Update Pydantic models when changing JSON data structure
4. Inventory filters don't support month (no time dimension)
5. Revenue goals: $800K/month single, $9.6M YTD all months

## Design System
- Colors: Slate/gray (#0f172a, #64748b, #e2e8f0)
- Status: green/blue/yellow/red
- Charts: Custom SVG, CSS Grid for layouts
- Global styles live in `client/src/App.vue`
- No emojis in UI
