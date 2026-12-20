# ForgeOps Developer Portal — UI/UX Plan

Status: **Complete** (M3 dashboard wiring done; M4 Alerts slice done 2026-12-19; Phase 01.3 serves the built SPA and platform API through the Nginx runtime container; Phase 02.1 wires Users and Audit Logs; Phase 02.2 wires Registry, Deployment, Release Management, and Rollback; Phase 02.3 wires Security Center, Backup & Recovery, and Settings; Phase 03.1 adds guarded deploy/rollback actions; Phase 03.2 adds responsive shell, mobile navigation, and all-routes/two-theme smoke tests; M01 adds admin-only AI provider configuration with encrypted key storage; M02 replaces the Projects placeholder with a real registry (create, edit, archive/restore, history); M03 adds the Self-Service Portal with projects, release routing, pipeline status, documentation and an approval-tracked deployment request workflow; M04 adds the local OCI registry with manifest metadata, audited promotion and proposal-only cleanup; M05 adds release evidence passports with missing-evidence reporting and traceability; M06 adds supply-chain tool status, SBOM/signature integration and remediable security findings; M07 adds Restic status, snapshots, backup/check and confirmed admin-only restore with run history; all 20 module entries live; 126 web tests passing; Phase 12 final demonstration, documentation, and interview prep complete).

## 1. Audit result

| Question | Finding |
|---|---|
| Existing frontend? | **None.** No React/Vue/HTML application exists in the repo. |
| Existing API? | Node.js/Express Task API (`app/`) on `127.0.0.1:3000`. |
| Existing UIs? | Gitea, Jenkins and Grafana ship their own web UIs. |
| Backend for the portal? | Does not exist yet. |

Therefore the "preserve the existing framework" rule has nothing to preserve,
and the spec's fallback applies: propose a modern React architecture.

## 2. Proposed architecture

```mermaid
flowchart LR
    subgraph Browser
        UI[React + TypeScript SPA]
    end
    subgraph Host[Ubuntu 22.04 / rootless Podman]
        GW[FastAPI platform API :8090]
        GITEA[Gitea :3001]
        JENKINS[Jenkins :8082]
        PROM[Prometheus :9090]
        LOKI[Loki :3100]
        AM[Alertmanager :9093]
        PODMAN[Podman socket]
        NGINX[Nginx :8080]
    end
    UI -->|/api| GW
    GW --> GITEA
    GW --> JENKINS
    GW --> PROM
    GW --> LOKI
    GW --> AM
    GW --> PODMAN
    NGINX --> UI
```

- **Frontend:** React 18 + TypeScript + Vite, React Router, TanStack Query.
  Styling with CSS custom properties (design tokens) and small custom
  components; no heavyweight UI kit.
- **Portal backend:** FastAPI service (`apps/platform-api/`) that aggregates
  Gitea/Jenkins/Prometheus/Loki/Alertmanager/Podman data server-side. The
  browser never receives service credentials.
- **Auth/RBAC:** local users with roles `admin`, `developer`, `viewer`;
  hashed passwords; session tokens; permission checks in the API and UI.
- **Serving:** built static assets behind the existing Nginx.

## 3. Design tokens (from the spec)

| Token | Dark | Light |
|---|---|---|
| Background | `#000000` | `#F7F7F7` |
| Sidebar | `#080808` | `#FFFFFF` |
| Panel | `#101010` | `#FFFFFF` |
| Panel secondary | `#151515` | `#F9FAFB` |
| Hover | `#1C1C1C` | `#F3F4F6` |
| Selected nav | `#242424` | `#E5E7EB` |
| Border | `#292929` | `#E5E7EB` |
| Text | `#F5F5F5` | `#18181B` |
| Text secondary | `#A1A1AA` | `#52525B` |
| Success | `#22C55E` | `#16A34A` |
| Warning | `#F59E0B` | `#D97706` |
| Error | `#EF4444` | `#DC2626` |

Rules: dark mode is genuinely black (no navy/blue tint); status colours only;
theme switcher supports Dark / Light / System, applies instantly and persists
per user.

## 4. Pages (18 modules)

Dashboard, Projects, Source Control, CI/CD Pipelines, Build Management,
Container Management, Registry, Deployment, Release Management, Rollback,
Security Center, Infrastructure, Monitoring, Logs, Alerts, Backup & Recovery,
User Management, Audit Logs, Settings.

Each page: title, description, actions, real data, loading/empty/error states.

## 5. Milestones

| # | Milestone | Deliverable |
|---|---|---|
| M1 | Design system + shell | **Done** — tokens, shell, theme switching, primitives; 9 tests pass, production build verified |
| M2 | Platform API foundation | **Done** — FastAPI app, six adapters, JWT/RBAC login, audit trail; 27 tests, live health `up` |
| M3 | Dashboard | **Done** — login, JWT storage, /api/v1/summary, real service/metric cards, Nginx /api proxy |
| M4 | First module pages | **Done** — Alerts, Monitoring, Source Control, Pipelines, Builds, Logs wired to real APIs |
| M5 | Remaining modules | **Done** — all 18 module pages live: Containers, Registry, Deployment, Release Management, Rollback, Security Center, Infrastructure, Backup & Recovery, Users, Audit Logs, Settings wired to real APIs |
| M6 | Integration + hardening | **Done** — guarded deploy/rollback controls with developer/admin RBAC, explicit confirmation modals, status-aware enablement, safe feedback, and API audit records |
| M7 | Responsive + testing | **Done** — mobile navigation drawer, responsive layout/CSS, theme-token overlays and shadows, cleaned login/log styling, all routes smoke-tested in dark and light themes with zero console errors, docs updated |

## 6. Resource estimate

| Component | Approx. RAM |
|---|---|
| Vite dev server | 150–300 MB (development only) |
| Built SPA | served by Nginx, ~0 MB |
| FastAPI platform API | 60–120 MB |

## 7. Rules

- Every operational value comes from a real service; demo data is labelled.
- Destructive actions (deploy, rollback, delete, restore) require RBAC and
  confirmation.
- No credentials in frontend code.
- Each milestone is tested, documented and reported before the next one.
- Existing services keep their own UIs; the portal aggregates rather than
  reimplements them.

## 8. Open approvals needed

1. Approve the stack (React + Vite + TypeScript, FastAPI platform API).
2. Approve adding `apps/platform-api/` and `apps/web/` directories.
3. Approve the M1 scope (design system + shell only).

## 9. Phase 02.1 verification (2026-12-20)

- Platform API: 83 passed, 1 optional PostgreSQL integration test skipped.
- Web: 29 passed; `tsc --noEmit && vite build` succeeded.
- `/users`: admin-only user table with create-user modal, role selector,
  activate/deactivate confirmation, and password-reset modal; all mutations
  call the real Platform API and render success/error feedback.
- `/audit`: newest-first audit table with action filter, limit 100, refresh,
  and loading/empty/error states.
- Shared API helpers now support authenticated `POST` and `PATCH` plus
  FastAPI validation-message extraction; tokens still live in localStorage
  and `401` responses clear them centrally.

## 10. Phase 02.2 verification (2026-12-20)

- Platform API: 95 passed, 1 optional PostgreSQL integration test skipped.
- Web: 36 passed across 13 test files; `tsc --noEmit && vite build` succeeded.
- `/registry`: local Podman image inventory with tags, short IDs, creation
  time, size, and container usage; states clearly that no remote registry is
  contacted.
- `/deployments`, `/releases`, `/rollback`: read-only history from
  `deployment/releases.log` plus the current `api_green`/`api_blue` Nginx
  upstream ports, with loading/empty/error states and no execute controls.
- Compose configuration validates with read-only mounts for the deployment log
  directory and Nginx config directory; Gitleaks scan reported no leaks.

## 11. Phase 02.3 verification (2026-12-20)

- Platform API: 113 passed, 1 optional PostgreSQL integration test skipped.
- Web: 46 passed across 16 test files; `tsc --noEmit && vite build` succeeded.
- `/security`: read-only Security Center showing gate status, Gitleaks config
  counts/canary flag, and Gitleaks/Trivy report metadata with loading/error
  states; raw report contents and rule expressions are never displayed.
- `/backup`: read-only Backup & Recovery run inventory with completeness,
  quiesce flag, git branch/commit, file count/size/names, and empty/unavailable
  states; no backup or restore actions are exposed.
- `/settings`: non-secret runtime settings, sanitized integration endpoint
  map, and theme selector scoped to the page; credentials are never returned.
- Compose configuration validates with read-only mounts for `deployment/`,
  `containers/nginx/`, `security/`, and `backups/`; Gitleaks scan reported no
  leaks.

## 12. Phase 03.2 verification (2026-12-20)

- Web: 99 passed across 18 test files; `tsc --noEmit && vite build` succeeded.
- Every nav route (Dashboard, Projects, Source Control, CI/CD Pipelines,
  Build Management, Container Management, Registry, Deployment, Release
  Management, Rollback, Security Center, Infrastructure, Monitoring, Logs,
  Alerts, Backup & Recovery, User Management, Audit Logs, Settings) plus the
  login page and the not-found page renders in both dark and light themes
  with no `console.error` calls.
- Shell tests cover the mobile navigation drawer (open/close, Escape,
  backdrop click, navigate-away close), the desktop sidebar collapse with
  localStorage persistence, and topbar menu toggle state.
- Responsive CSS: page headers and action rows wrap, summary/dashboard
  grids collapse to a single column below 860px, cards/modal bodies scroll
  inside bounded modals, log rows and table containers use overflow rules
  instead of inline styles, and long values wrap.
- Theme tokens now include shared `--overlay`, `--shadow-menu`,
  `--shadow-modal`, and `--on-danger` tokens used by the sidebar drawer,
  search dropdowns, and modal overlays in both themes.
- React Router v7 future flags are opted in in the test router setup so no
  future-flag warnings appear.

## 13. Phase 03.1 verification (2026-12-20)

- Platform API: 134 passed, 1 optional PostgreSQL integration test skipped.
- Web: 54 passed across 16 test files; `tsc --noEmit && vite build` succeeded.
- `/deployments` and `/rollback`: action controls appear only when the caller
  has developer/admin role, actions are enabled, scripts are available, and no
  action is in flight. Confirmation dialogs require an explicit checkbox; the
  deploy dialog validates the optional version and the rollback dialog warns
  about live traffic. Outcomes and API errors render as notices without
  exposing script output; history reloads after each action.
- Viewers and disabled runtimes see an explanatory notice instead of action
  controls.
- Backend tests cover 401/403 RBAC, strict boolean confirmation, version
  validation, success/failure audit records, 409 single-flight conflicts, 503
  disabled runtime, safe runner exceptions, script timeout/missing/non-executable
  paths, and stdout/stderr non-disclosure.
- Compose configuration validates with `FORGEOPS_ACTIONS_ENABLED=false` and
  `nginx -t` passed; Gitleaks scan reported no leaks.
- Live deploy/rollback scripts were not executed (stack stopped); execution was
  verified through stub scripts and a fake runner.

## Interview preparation

**Beginner:** Why did the sidebar become a drawer on small screens?
**Answer:** Narrow viewports cannot fit the full navigation rail, so below 860px the sidebar is fixed off-canvas behind a hamburger button; the toggle button is hidden on mobile because the drawer itself provides navigation.

**Intermediate:** Why do summary grids use `minmax(min(180px, 100%), 1fr)`?
**Answer:** The `min()` fallback lets grids collapse to one column on very narrow screens instead of overflowing the viewport; it keeps auto-fit behaviour on wider screens.

**Advanced:** Why do modals get `max-height`, `overflow-y: auto` on the body, and `flex-shrink: 0` on the header/footer?
**Answer:** A flex column constrains the dialog to the viewport height, while only the body scrolls; fixed header/footer keep the title and actions visible.

**Scenario:** A route renders but the console shows a React Router future-flag warning in tests. What is the fix?
**Answer:** Opt in early with the `future={{ v7_startTransition: true, v7_relativeSplatPath: true }}` prop on `MemoryRouter`/`BrowserRouter` (or the router under test) so tests do not warn and the app matches the v7 behaviour.
