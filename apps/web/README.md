# ForgeOps Web

Developer portal for ForgeOps: React 18 + TypeScript + Vite.

## Commands

```bash
npm install
npm run dev      # http://127.0.0.1:5173
npm test         # vitest
npm run build    # type-check + production bundle in dist/
```

## Container runtime

The production SPA is built in `apps/web/Containerfile` and served by the
`forgeops-nginx` portal container on `http://127.0.0.1:8080`; `/api/...` is
proxied to the platform API. See `docs/containerization.md`.

## Milestone 1 (current)

- Design tokens for the pure-black dark theme and the white light theme.
- Theme switcher (dark / light / system) with persistence.
- Application shell: collapsible sidebar, top bar with breadcrumb, module
  search, notifications, theme selector and account menu.
- Reusable primitives: Button, Card, StatusBadge, Spinner, EmptyState,
  ErrorState, DataTable, Modal/ConfirmDialog, Tabs, Dropdown, Pagination.
- 19 module routes with honest empty states.

No live data yet: the platform API arrives in Milestone 2. Values that need
real data are shown as `—` / `unknown`, never fabricated.
