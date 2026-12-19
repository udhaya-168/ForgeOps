# ForgeOps Architecture

Status: Target architecture (planned). Components are introduced phase by phase.

## 1. Overview

ForgeOps is a self-hosted platform on Ubuntu 22.04. It builds, tests, secures,
deploys, and observes a real application: the ForgeOps Task Management API.

The platform is intentionally local-only. There is no cloud infrastructure.

## 2. Design goals

1. Enterprise-style lifecycle on one local machine.
2. Rootless, Docker-free container workflow using Podman.
3. Small, measurable resource footprint.
4. Strong teaching value for DevOps, DevSecOps, and SRE.
5. Deterministic builds, versioned releases, and safe rollback.
6. Security gates before deployment.
7. Observability with metrics, logs, and health checks.

## 3. Logical planes

### 3.1 Delivery plane

Developer → Git/Gitea → Jenkins → Scans → Image → Deploy → Verify → Release/Rollback

- Git/Gitea stores source and change history.
- Jenkins runs a declarative pipeline.
- Gitleaks scans source for secrets.
- Trivy scans dependencies and images.
- Podman builds OCI images.
- Deployment is local and version-based.
- Health checks decide release or rollback.

### 3.2 Runtime plane

Nginx reverse proxy → ForgeOps API → PostgreSQL

- Nginx is the single local entry point for the API.
- The API is a Node.js/Express REST service.
- PostgreSQL is the persistent datastore.
- The database is not exposed publicly; it is reachable only on the internal network.
- The API container runs as a non-root user.

### 3.3 Observability plane

API `/metrics` + Node Exporter → Prometheus → Grafana

- The API exposes Prometheus-format metrics.
- Node Exporter exposes host metrics.
- Prometheus scrapes both.
- Grafana visualizes dashboards and supports alerting experiments.
- Structured application logs are collected for troubleshooting.

## 4. Component responsibilities

| Component | Responsibility | Phase |
|---|---|---|
| Git | Local version control | 1 |
| Node.js/Express API | Business endpoints and health/metrics | 2 |
| PostgreSQL | Persistent task storage | 3 |
| Podman/Podman Compose | Rootless OCI runtime and local stacks | 4 |
| Nginx | Reverse proxy and blue/green routing | 4/10 |
| Gitea | Self-hosted source control | 5 |
| Jenkins | CI/CD automation | 6 |
| Ansible | Idempotent configuration automation | 7 |
| Trivy | Dependency/image vulnerability scanning | 8 |
| Gitleaks | Secret scanning | 8 |
| Prometheus | Metrics storage and querying | 9 |
| Grafana | Dashboards and alert visualization | 9 |
| K3s | Advanced orchestration extension | 11 |

## 5. Communication paths

- Developer ↔ Gitea: local Git over HTTP/SSH.
- Gitea ↔ Jenkins: webhook or polling trigger.
- Jenkins ↔ Podman: CLI builds/tests/scans/deploys.
- Nginx ↔ API: HTTP on an internal container network.
- API ↔ PostgreSQL: TCP on an internal container network.
- Prometheus ↔ API/Node Exporter: HTTP scrape endpoints.
- Grafana ↔ Prometheus: HTTP datasource queries.

## 6. Security boundaries

- No credentials in Git. Use `.env.example` templates and local `.env` files.
- Database is internal-only.
- API container runs as non-root.
- Secret scanning (Gitleaks) blocks leaks.
- Dependency/image scanning (Trivy) creates vulnerability gates.
- Rootless Podman reduces host privilege exposure.
- Logs and reports must not include secrets.

## 7. Release strategy

Each release is a versioned OCI image tag. Deployment verifies `/health` and
`/version` before promoting a release. A failed verification triggers rollback
to the last known-good version. Blue/green simulation is introduced later with
Nginx routing between two color services.

## 8. Resource strategy

Host limits: 2 CPU cores / 4 threads, 16 GiB RAM.

Rules:
- Run only the services needed for the active milestone.
- Use lightweight configurations and minimal plugins.
- Set container resource limits where podman-compose 1.6.0 supports them.
- Measure before and after adding components:
  - `free -h`
  - `uptime`
  - `podman stats --no-stream`
  - `ss -tulpen`
- Kubernetes/K3s is introduced only if measurements show acceptable headroom.

## 9. Non-goals

- No cloud deployment.
- No Docker daemon or Docker CLI replacement.
- No full GitLab/ColdStart-style heavyweight platform.
- No high-availability cluster on the laptop.
- No premature Kubernetes adoption.

## 10. Documentation references

- Setup: `docs/setup.md`
- Decision record: `docs/decisions/ADR-0001-initial-architecture.md`
- Working rules: `AGENTS.md`
