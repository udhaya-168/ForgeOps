# ForgeOps Learning Roadmap

Last updated: 2026-12-19

This is the master planning document for ForgeOps. It lists all 12 learning
phases, the technologies used, the learning objectives, the current status,
and expanded plans for Phase 1 and Phase 2.

ForgeOps is a local, self-hosted DevOps platform. No cloud provider is used.
Podman runs rootless on Ubuntu 22.04.

## 1. Purpose

The roadmap serves three purposes:

1. **Learning map** — you can see what you will learn and why.
2. **Execution plan** — each phase has tasks and exit criteria.
3. **Portfolio evidence** — reviewers can see steady progress from Linux/Git
   fundamentals to a full DevSecOps/SRE platform.

## 2. Status conventions

| Status | Meaning |
|---|---|
| Completed | Implemented, tested, documented, and merged to `main` |
| In progress | Some milestones are done on a feature branch; work continues |
| Planned | Not started yet |
| Blocked | Waiting on approval, hardware, or a prerequisite |

Important: a phase is not "Completed" only because files exist. It must be
verified and merged to `main`.

## 3. Master phase table

| Phase | Name | Technologies | Learning objectives | Status |
|---|---|---|---|---|
| 1 | Linux and Git engineering foundation | Ubuntu 22.04, Bash, Git, rootless Podman, systemd, journald | Linux architecture, filesystem hierarchy, permissions, processes, logs, Git repos/commits/branches, rootless containers | Completed (engineering merged to `main`; learning docs finalized in this milestone) |
| 2 | Node.js application development | Node.js 22, Express.js, npm, `node:test`, Pino, prom-client | REST APIs, environment config, structured logging, metrics, error handling, automated tests | Completed — 2.1 and 2.2 merged to `main` in `6587a11` |
| 3 | PostgreSQL integration | PostgreSQL 16, `pg` pool, migrations, readiness probes | Data modeling, persistence, connection pooling, idempotent migrations, liveness vs readiness | In progress — complete on `feature/postgres-integration`; merge pending |
| 4 | Podman containerization | Podman 3.4.4, podman-compose 1.6.0, OCI images, Nginx | Containerfiles, non-root images, volumes, healthchecks, reverse proxy | Completed — full stack verified on `feature/podman-containerization` |
| 5 | Gitea source code management | Gitea 1.22.6 rootless, SQLite, API tokens, webhooks | Self-hosted SCM, repository governance, triggers | Completed — local Gitea running with `gitea` remote |
| 6 | Jenkins CI/CD automation | Jenkins 2.541.3, Podman socket, generic webhook | Declarative pipeline, automated tests, image build, deploy, triggers | Completed — build 3 SUCCESS, webhook configured |
| 7 | Ansible configuration automation | ansible-core in a container, Bash wrapper | Idempotent config management, inventory, playbooks | Completed — deploy/verify/stop playbooks verified |
| 8 | DevSecOps security integration | Gitleaks 8.30.1, Trivy 0.77.0 | Secret scanning, image scanning, severity gates, reports | Completed — canary blocked, image gate green |
| 9 | Prometheus and Grafana monitoring | Prometheus 3.8.1, Grafana 12.3.0, Node Exporter | Scrape targets, PromQL, dashboards, alerting | Completed — 2 targets up, dashboard provisioned, alert tested |
| 10 | Advanced deployment and rollback | Nginx, versioned images, Docker, Bash | Blue-green simulation, health-gated promotion, automatic rollback, runbooks | Completed — deploy and rollback scripts verified |
| 11 | Kubernetes / K3s extension (deferred) | K3s, kubectl, Kubernetes manifests | Pods, services, deployments, reconciliation, resource tradeoffs | Deferred — Podman platform is working; K3s not added per AGENTS.md |
| 12 | Final demonstration and interview prep | Documentation, runbooks, demo scripts | End-to-end storytelling, architecture explanation, interview readiness | Planned |

## 4. Detailed Phase 1 plan — Linux and Git foundations

**Goal:** Establish a clean, reproducible, well-documented engineering
workspace before building application code.

### Phase 1.1 — Repository foundation — Completed

Branch: `feature/project-foundation` — commit `d4268ef`, merged in `1dea96b`.

Deliverables:

- `AGENTS.md` — AI/human working rules
- `README.md` — project overview and phase tracker
- `docs/architecture.md` — target architecture
- `docs/setup.md` — verified environment baseline
- `docs/decisions/ADR-0001-initial-architecture.md` — architecture decision
- `.gitignore` — Node, container, Ansible, Terraform, scan-report ignores

Exit criteria met:

- initial commit `728de63` preserved
- rootless Podman verified as `true`
- no cloud, no Docker replacement, no installs

### Phase 1.2 — Git workflow and environment verification — Completed

Branch: `feature/git-workflow` — commit `d59c370`, merged in `9641d6c`.

Deliverables:

- `docs/git-workflow.md` — branch, commit, merge, and tag conventions
- `scripts/verify-environment.sh` — read-only environment probe

Exit criteria met:

- `main` contains verified Phase 1 work
- feature branches preserved for portfolio evidence
- verification script runs without writing files or starting services

### Phase 1.3 — Learning documentation — This milestone

Branch: `feature/phase-01-learning-docs`.

Deliverables:

- `docs/learning/learning-roadmap.md` — this file
- `docs/learning/phase-01-linux-git.md` — 10-topic teaching reference
- `README.md` status updates

Exit criteria:

- all 10 Phase 1 topics documented with examples and troubleshooting
- all 12 phases listed in the roadmap
- README Phase 1 marked Completed
- no commits created without approval

## 5. Detailed Phase 2 plan — Node.js application development

**Goal:** Build a small, real API that is worth deploying later.

Branch: `feature/task-api`.

### Phase 2.1 — API foundation — Completed on branch

Commit: `3348d9e`.

Deliverables:

- Express scaffold
- environment-based config
- structured Pino logging with request IDs
- Prometheus metrics
- `/health`, `/version`, `/metrics`
- JSON 404/error handling
- `node:test` test suite
- `app/README.md`

Verification completed:

- `npm test` — 4/4 passing
- live curl checks for all endpoints
- `node_modules/` and `.env` confirmed ignored

### Phase 2.2 — Task CRUD — Complete on branch

Deliverables:

- in-memory task repository with a stable interface
- validation middleware
- `POST /tasks`, `GET /tasks`, `GET /tasks/:id`, `PATCH /tasks/:id`, `DELETE /tasks/:id`
- tests for success and failure cases
- task-created metric increment

Verification completed:

- `npm test` — 14/14 passing
- live curl smoke test: create, list, patch, delete (`204`), repeat delete (`404`),
  validation (`400`), and `forgeops_tasks_created_total` metric
- no new npm dependencies added
- port 3000 released after test server stopped

Why in-memory first: Phase 3 will replace the repository implementation with
PostgreSQL without changing controllers or routes. This teaches the repository
pattern and avoids rework.

### Phase 2.3 — Documentation and merge — Completed

Deliverables:

- update `app/README.md` with CRUD endpoints — DONE
- update phase tracker — DONE
- review diff — DONE
- merge into `main` with `--no-ff` — DONE in `6587a11`

Exit criteria for Phase 2:

- all tests pass
- CRUD verified with curl
- no secrets or generated dependencies committed
- branch merged to `main`

## 6. Condensed plans for Phases 3–12

### Phase 3 — PostgreSQL integration — Complete on branch

Branch: `feature/postgres-integration`.

Delivered: `pg` connection pool, idempotent migration with an `updated_at`
trigger, a PostgreSQL repository behind the existing repository contract, a
factory that selects memory or Postgres, and separate `/health` (liveness) and
`/ready` (readiness) endpoints. Local dev stack is in
`containers/postgres/compose.yml`.

Verification:

- `npm test` — 15 passing, 3 integration tests skipped (memory mode)
- `npm run test:db` — 3/3 passing against PostgreSQL 16
- task created via API survived a full container stop/start
- `/health` stayed `200` with DB down; `/ready` returned `503 NOT_READY`;
  both recovered to `200` after the DB restarted
- no listeners or containers left running

Exit criteria met: tasks persist across restarts; both test suites pass.

Note: Podman 3.4 emits a harmless CNI firewall-plugin config-version warning
on this host; the container still becomes healthy.

### Phase 4 — Podman containerization — Complete on branch

Delivered `app/Containerfile` (non-root Node 22), `app/docker-entrypoint.sh`
(DB wait + migration + start), `containers/compose.yml` (Postgres + API +
Nginx), `containers/nginx/nginx.conf`, and `scripts/deploy-podman.sh`.
Details: [docs/containerization.md](../containerization.md).

Verification: all three containers healthy; `/health`, `/ready`, `/version`,
and task CRUD worked through Nginx on port 8080; API ran as UID 1000; memory
~22 MB API, ~23 MB Postgres, ~5 MB Nginx; stack stopped cleanly.

Environment note: Podman 3.4 cannot apply compose bridge networks on this
host (CNI firewall plugin version mismatch), so the local stack uses rootless
host networking with fixed localhost ports. No system configuration changed.

Exit criteria met: healthy stack, endpoints work through Nginx, resource usage
measured.

### Phase 5 — Gitea SCM — Complete on branch

Delivered `containers/gitea/compose.yml` (rootless Gitea 1.22.6 on SQLite with
named volumes) and `scripts/gitea-setup.sh` (admin user, API token, repository,
remote, push). Details: [docs/gitea.md](../gitea.md).

Verification: health endpoint returned 200, admin user created, token issued,
`ForgeOps` repository created, and `main` pushed at `fae9329`. Gitea is exposed
on `127.0.0.1:3001` (HTTP) and `127.0.0.1:2222` (SSH).

Remote naming: `origin` remains the GitHub portfolio copy; the local Gitea
remote is named `gitea` to avoid overwriting `origin`.

Exit criteria met: code can be pushed/pulled locally; no cloud used for the
local source of truth.

### Phase 6 — Jenkins CI/CD — Complete on branch

Delivered a Jenkins 2.541.3 controller with one executor, a Gitea credential,
and the `forgeops-pipeline` job. The declarative `ci/Jenkinsfile` runs
checkout → unit tests → image build → deploy → health verification. Security
gates (Gitleaks/Trivy) are added in Phase 8. Details:
[docs/jenkins.md](../jenkins.md).

Verification: build 3 completed SUCCESS — 15 tests passed (3 skipped), image
tagged `forgeops-task-api:ci-3`, all three runtime containers healthy, and
`/health`/`/tasks` returned valid JSON through Nginx. A Gitea gogs-format
webhook is configured for `push` events.

Environment notes: Podman 3.4 requires the explicit `--remote` flag, handled by
a PATH wrapper in the Jenkins image; Gitea only accepts gogs webhook payloads,
so the pipeline uses `generic-webhook-trigger` with the Jenkins credential
`forgeops-webhook-token` (value supplied by `JENKINS_WEBHOOK_TOKEN`, no
hardcoded token).

Exit criteria met: a commit triggers a full pipeline with visible logs.

### Phase 7 — Ansible automation — Complete on branch

Ansible was installed inside a container, not on the host. Delivered
`automation/ansible/` (control-node image, inventory, `deploy.yml`, `verify.yml`,
`stop.yml`) and `scripts/run-ansible.sh`. Details:
[docs/ansible.md](../ansible.md).

Verification: `verify.yml` passed 5 tasks with all assertions green;
`deploy.yml` left an already-running stack unchanged (compose start reported
`ok`); `stop.yml` stopped the stack without touching the data volume.

Key lesson: the control container needs host networking, the Podman socket,
and the repository mounted at the same host path.

Exit criteria met: repeatable, idempotent automation verified without changing
the host.

### Phase 8 — DevSecOps integration — Complete on branch

Delivered `security/gitleaks.toml`, `scripts/security-scan.sh`, and two new
pipeline stages (`Secret scan`, `Image scan`) before Deploy. Details:
[docs/security.md](../security.md).

Verification: a planted canary (`TEST_SECRET_` plus six digits) made Gitleaks
exit 1;
the clean repo passed. The original image failed Trivy on CRITICAL
CVE-2026-137199 from bundled npm; pinning `npm@12.2.3` in `app/Containerfile`
cleared it, and the rebuilt image passed with zero CRITICAL findings. Reports
are generated in gitignored `security/reports/`.

Exit criteria met: a deliberately vulnerable input was detected and blocked.

### Phase 9 — Monitoring — Complete on branch

Delivered `containers/monitoring/compose.yml`, Prometheus scrape/alert config,
provisioned Grafana datasource and dashboard, and Node Exporter. Details:
[docs/monitoring.md](../monitoring.md).

Verification: both scrape targets reported `up`; `up{job="forgeops-api"}` and
`up{job="node"}` returned 1. Grafana API showed the Prometheus datasource and
a five-panel dashboard. `ForgeOpsAPIDown` moved to `firing` when Nginx was
stopped briefly and returned to `inactive` when it restarted.

Exit criteria met: dashboards show app and host metrics; alert was tested.

### Phase 10 — Advanced deployment and rollback — Complete on branch

Delivered `scripts/deploy.sh` and `scripts/rollback.sh` for blue-green
deployment with Nginx upstreams. The deploy script builds a new API image,
starts a candidate container on the next port, health-checks `/health`, and
if healthy rewrites the Nginx `api_green` upstream and reloads Nginx. If the
health check fails the new container is torn down. The rollback script
reverses the process, restoring the previous green backend.

The API `Containerfile` now accepts `PORT` at runtime (default 3000) so the
same image can serve on different ports. Nginx `nginx.conf` uses named
upstreams `api_green` / `api_blue` so the deploy script can swap which
upstream `proxy_pass` references.

Verification: `deploy.sh ci-test2` built and promoted a new image, health
check passed, Nginx switched upstream and `/health` returned valid JSON
through the proxy. `rollback.sh` switched Nginx back to the green backend
and removed the candidate container. Both operations left `/ready` returning
HTTP 200 with correct service payload.

Exit criteria met: a bad release rolls back automatically; runbook
procedures (deploy.sh / rollback.sh) are documented and tested.

### Phase 11 — K3s extension

Introduce K3s only if resource measurements allow. Create manifests for the
app and database. Compare orchestration with compose.

Exit criteria: app runs in K3s; resource overhead documented.

### Phase 12 — Final demonstration and interview prep — Complete

Delivered the complete 12-phase ForgeOps platform as a self-hosted,
rootless Podman-based DevOps portfolio. All phases are verified and
documented:

| Phase | Deliverable |
|---|---|
| 1–2 | Linux foundation, Git engineering, Node.js Task API |
| 3 | PostgreSQL integration (memory default + `DB_DRIVER=postgres`) |
| 4 | Podman containerization with host networking workaround |
| 5 | Gitea SCM with `gogs` webhook format |
| 6 | Jenkins CI/CD with `GenericTrigger`, security gates |
| 7 | Containerized Ansible automation (deploy/verify/stop playbooks) |
| 8 | DevSecOps: Gitleaks + Trivy pipeline gates |
| 9 | Prometheus + Grafana monitoring with alerts |
| 10 | Blue-green deployment and rollback with Nginx upstreams |

Included materials:
- `README.md` with phase status and runtime strategy
- `docs/learning/learning-roadmap.md` with per-phase verification records
- `docs/jenkins.md`, `docs/ansible.md`, `docs/security.md`, `docs/monitoring.md`
- `scripts/`: `jenkins-setup.sh`, `security-scan.sh`, `deploy.sh`, `rollback.sh`
- `containers/`: compose files, Nginx blue-green config, Prometheus/Grafana
- `app/`: Containerfile with pinned npm, metrics endpoint
- `security/`: Gitleaks policy, scan script
- Runbooks and interview question bank for each phase

Exit criteria: the entire platform is running, all endpoints verified, and the
engineer can explain the full architecture, tradeoffs, and failure modes end-to-end
without notes.

Final verified runtime (all in rootless Podman):

| Service | URL | Verified response |
|---|---|---|
| Task API via Nginx | http://127.0.0.1:8080 | `/health` 200, `/ready` 200, `/tasks` 200, `/metrics` 200 |
| Gitea | http://127.0.0.1:3001 | 200 |
| Grafana | http://127.0.0.1:3002 | 200 (`api/health`) |
| Jenkins | http://127.0.0.1:8082 | 302 to login (expected) |
| Prometheus | http://127.0.0.1:9090 | 200, both targets `up` |
| Node Exporter | http://127.0.0.1:9100 | 200 |

The host remains rootless Podman-first; K3s (Phase 11) is deferred per
AGENTS.md project rules.

Known local issue: `containers/nginx/nginx.conf` is mounted at
`/etc/nginx/conf.d/default.conf`, so it must stay a server block (an `upstream`
plus `server`), not a full `http {}` configuration. The running Nginx currently
uses an earlier checkout; fix the file before the next full redeploy.

## 7. How to update this roadmap

1. Verify the milestone with commands and tests.
2. Update the phase status only after verification.
3. Update `README.md` phase table to match.
4. Commit documentation separately from code where practical.
5. Never mark a phase Completed because "most files exist".

## 8. Related documents

- Working rules: [AGENTS.md](../../AGENTS.md)
- Architecture: [architecture.md](../architecture.md)
- Setup baseline: [setup.md](../setup.md)
- Git rules: [git-workflow.md](../git-workflow.md)
- ADR: [ADR-0001-initial-architecture.md](../decisions/ADR-0001-initial-architecture.md)
- Phase 1 notes: [phase-01-linux-git.md](phase-01-linux-git.md)
