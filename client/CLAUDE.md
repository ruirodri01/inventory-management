# CLAUDE.md - Client

Frontend-specific rules. Commands and architecture are in the root `CLAUDE.md`.

## Conventions

- **Components**: Composition API only. Views use `export default { setup() }`; several components use `<script setup>`. Match the file you are editing.
- **API calls**: add them to `src/api.js`. Methods return `response.data`, and filter params equal to `'all'` are omitted.
- **Filters**: read them from `useFilters()`, pass `getCurrentFilters()` to the API, and `watch` the refs the view depends on to refetch. Inventory has no month filter.
- **Strings**: use `t('...')` from `useI18n()` and add each key to both `src/locales/en.js` and `ja.js`.
- **Money**: format with `src/utils/currency.js`, passing `currentCurrency`.
- **Routes**: registered in `src/main.js`; nav links are in `src/App.vue`.
- **Data loading**: show loading and error states.
- **v-for keys**: use a unique field (`id`, `sku`, `month`), never the index.
- **Dates**: check validity before calling date methods.
- **Charts**: custom SVG, with the data prepared in computed properties. No chart library.
