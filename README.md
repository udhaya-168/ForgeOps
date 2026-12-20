# ForgeOps

## Self-Hosted Enterprise DevOps Automation Platform

ForgeOps is a local, self-hosted DevOps platform that automates the software
delivery lifecycle: source control, continuous integration, containerization,
security scanning, deployment, monitoring, and rollback.

The project is also a structured learning environment for DevOps, DevSecOps,
and Site Reliability Engineering (SRE).

### Project objective

Build an enterprise-style platform locally that demonstrates:

1. Source Code Management (Git + Gitea)
2. Continuous Integration (Jenkins + Declarative Pipeline)
3. Continuous Delivery (versioned releases, local deployment, rollback)
4. Containerization (Podman, Podman Compose, OCI images)
5. Configuration automation (Ansible, Bash, Python)
6. Application deployment (Nginx reverse proxy, health checks)
7. Security scanning (Trivy, Gitleaks)
8. Infrastructure monitoring (Prometheus, Node Exporter)
9. Application observability (metrics, structured logs)
10. Automated rollback and incident troubleshooting

### Core application

The platform delivers the **ForgeOps Task Management API**:

- Node.js + Express.js REST API
- PostgreSQL persistence
- Liveness endpoint (`/health`)
- Readiness endpoint (`/ready`)
- Version endpoint (`/version`)
- Prometheus metrics endpoint (`/metrics`)
- Structured logging and centralized error handling
- Environment-based configuration
- Input validation
- Automated tests
- Non-root container image

### Strict constraints

- Platform: Ubuntu 22.04 LTS
- Containers: rootless Podman and Podman Compose
- Deployment: local/self-hosted only
- No AWS, Azure, GCP, or cloud deployment
- Do not replace Podman with Docker
- Introduce heavyweight tools only when needed
- Measure CPU and RAM when adding components

### Architecture overview

Developer → Git/Gitea → Jenkins →
Test + Security Scans → Podman Image Build →
Local Deployment (app + PostgreSQL + Nginx) →
Health Verification → Release or Rollback

Observability runs alongside the platform:

App `/metrics` + Node Exporter → Prometheus → Grafana

Full details: [docs/architecture.md](docs/architecture.md)

### Technology stack

- Source control: Git, Gitea
- Application: Node.js, Express.js, PostgreSQL
- CI/CD: Jenkins, Jenkins Declarative Pipeline
- Containerization: Podman, Podman Compose, OCI images
- Automation: Ansible, Bash, Python
- Reverse proxy: Nginx
- DevSecOps: Trivy, Gitleaks
- Monitoring: Prometheus, Grafana, Node Exporter
- Advanced extension: K3s/Kubernetes (only after the Podman platform works)

### Runtime strategy

ForgeOps runs in **two stages**, in this order:

1. **Podman first (Phases 4–10).** The complete platform — API, PostgreSQL,
   Nginx, Gitea, Jenkins, Trivy, Gitleaks, Prometheus, and Grafana — runs as
   rootless Podman containers on Ubuntu 22.04. This is the primary, verified
   runtime and the basis for all portfolio evidence.
2. **Kubernetes later (Phase 11).** K3s manifests are an advanced extension
   added only after the Podman stack is working and resource measurements allow
   it. The same OCI images are reused; no application rewrite is needed.

There is no cloud deployment in either stage. Docker never replaces Podman.

### Repository map

- `app/` — Task Management API source and tests
- `automation/` — Ansible, Bash, Python automation
- `ci/` — Jenkins pipeline and CI helpers
- `containers/` — Containerfiles and compose files
- `deployment/` — environment-specific deployment assets
- `docs/` — architecture, setup, decisions, runbooks, troubleshooting
- `kubernetes/` — K3s/Kubernetes manifests (advanced extension)
- `monitoring/` — Prometheus/Grafana/exporter configuration
- `scripts/` — reusable helper scripts
- `security/` — scan policies and scan reports
- `tests/` — cross-component tests

### Development phases

| Phase | Name | Status |
|---|---|---|
| 1 | Linux and Git engineering foundation | Completed |
| 2 | Node.js application development | Completed — merged to `main` in `6587a11` |
| 3 | PostgreSQL integration | Completed — memory default with opt-in PostgreSQL driver |
| 4 | Podman containerization | Completed — API, PostgreSQL, and Nginx run as rootless Podman containers |
| 5 | Gitea source code management | Completed — local rootless Gitea with `gitea` remote |
| 6 | Jenkins CI/CD automation | Completed — Gitea webhook triggers a verified 5-stage pipeline |
| 7 | Ansible configuration automation | Completed — containerized control node with deploy/verify/stop playbooks |
| 8 | DevSecOps security integration | Completed — Gitleaks and Trivy gates block the pipeline |
| 9 | Prometheus and Grafana monitoring | Completed — API/host scraping, provisioned Grafana dashboard, testable alerts |
| 10 | Advanced deployment and rollback | Completed — blue-green deploy/rollback scripts with Nginx upstreams |
| 11 | Kubernetes / K3s (advanced extension) | Planned |
| 12 | Final demonstration, documentation, interview prep | Planned |

### Implementation rules

Work happens in small, verified milestones. Before implementation:
inspect, explain, propose, and wait for approval.

Every implementation includes:
concept, architecture, implementation, commands, testing,
troubleshooting, interview preparation, documentation, and Git guidance.

See [AGENTS.md](AGENTS.md) for the full working rules and
[docs/git-workflow.md](docs/git-workflow.md) for branch and commit conventions.

### Getting started

Current milestone: Phase 03.2 — Portal responsive polish and verification.

### Local access

All services run locally in rootless Podman on this host:

| Service | URL | Login |
|---|---|---|
| Developer portal (via Nginx) | http://127.0.0.1:8080 | local ForgeOps account |
| Task API (health/ready/tasks via Nginx) | http://127.0.0.1:8080/health | none |
| Platform API (direct) | http://127.0.0.1:8090/docs | local ForgeOps account |
| Gitea | http://127.0.0.1:3001 | `GITEA_ADMIN_USER` / `GITEA_ADMIN_PASSWORD` |
| Grafana | http://127.0.0.1:3002 | `admin` / `GRAFANA_ADMIN_PASSWORD` |
| Jenkins | http://127.0.0.1:8082 | `JENKINS_ADMIN_USER` / `JENKINS_ADMIN_PASSWORD` |
| Prometheus | http://127.0.0.1:9090 | none |

Credentials are not stored in the repository. Supply them through environment
variables or gitignored `.env` files with mode `600`; there are no tracked
default passwords or webhook tokens. See
[docs/security.md](docs/security.md) for provisioning and rotation.

CI/CD is documented in [docs/jenkins.md](docs/jenkins.md).
Configuration automation is documented in [docs/ansible.md](docs/ansible.md).
Security gates are documented in [docs/security.md](docs/security.md).
Monitoring is documented in [docs/monitoring.md](docs/monitoring.md).
Backup and restore are documented in [docs/backup-restore.md](docs/backup-restore.md).
Centralized logging is documented in [docs/logging.md](docs/logging.md).
Alerting is documented in [docs/alerting.md](docs/alerting.md).
The developer portal is documented in [docs/ui-plan.md](docs/ui-plan.md).
The platform API is documented in [docs/platform-api.md](docs/platform-api.md).
The portal/API container runtime uses `containers/.env` (mode `600`, gitignored);
start from `containers/.env.example` and never commit real values.

The local Podman stack is documented in [docs/containerization.md](docs/containerization.md).
Local source control is documented in [docs/gitea.md](docs/gitea.md).

The complete 12-phase plan is in
[docs/learning/learning-roadmap.md](docs/learning/learning-roadmap.md).

Phase 1 teaching notes are in
[docs/learning/phase-01-linux-git.md](docs/learning/phase-01-linux-git.md).

Git branch, commit, and merge rules are documented in
[docs/git-workflow.md](docs/git-workflow.md).

Environment setup, baseline, and manual verification commands are documented in
[docs/setup.md](docs/setup.md).

Run the read-only environment check with:

```bash
./scripts/verify-environment.sh
```

Architecture decisions are recorded in
[docs/decisions/ADR-0001-initial-architecture.md](docs/decisions/ADR-0001-initial-architecture.md).

### Project status

Phase 1–11: Completed and verified. The platform runs as a rootless Podman
stack with local Gitea source control, a Jenkins pipeline with security gates,
Ansible playbooks for repeatable operations, Prometheus/Grafana monitoring,
and blue-green deployment with Nginx rollback. Phase 11 (K3s) is deferred
per AGENTS.md; the host remains Podman-first. Phase 01.1–01.4 hardening is
complete (security baseline, platform database foundation, portal/Podman
runtime, and CI baseline). Phase 02.1 adds admin-only user management (create,
role/status changes, password reset) and audit-log filtering in the portal.
Phase 02.2 adds read-only Registry (local Podman image inventory), Deployment,
Release Management, and Rollback views sourced from the blue-green release log
and Nginx upstream configuration. Phase 02.3 adds read-only Security Center
(scan gate metadata), Backup & Recovery (local backup run inventory), and
Settings (non-secret runtime configuration and theme selection), completing all
18 portal module pages. Phase 03.1 adds guarded deploy and rollback endpoints
and portal confirmation controls with developer/admin RBAC, strict
confirmation, single-flight locking, safe result handling, and audit records;
actions are disabled by default and in the Compose runtime.
Phase 03.2 adds the responsive portal work: a mobile navigation drawer, wrap
friendly headers/actions/grids, bounded scrollable modals and tables, token
based overlay/shadow variables for both themes, cleaned login and log query
styling, and an all-routes/two-theme smoke suite that renders every nav route
plus login and not-found with no `console.error` calls. K12 final
documentation and interview prep is in progress.
