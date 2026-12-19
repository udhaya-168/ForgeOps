# ForgeOps Project Status

| Field | Value |
|---|---|
| Updated | 2026-12-19 |
| Branch | `main` @ `6426d5d` |
| In-progress work | None |
| Next milestone | Developer portal UI (spec recorded, awaiting approval) |

## Module status (20-module target)

Legend: Done / Partial / In progress / Not started

| # | Module | Status | Notes |
|---|---|---|---|
| 01 | Infrastructure management | Partial | Single host documented; no inventory system |
| 02 | Source code management | Done | Gitea + Git, webhook, dual remotes |
| 03 | CI/CD automation | Done | Jenkins declarative pipeline, auto-trigger |
| 04 | Application development | Partial | Node.js Task API; no FastAPI/React app |
| 05 | Container management | Partial | Rootless Podman; host networking; no limits |
| 06 | Container registry | Not started | Gitea registry not enabled |
| 07 | Configuration management | Done | Containerized Ansible, 3 playbooks |
| 08 | Security engineering | Partial | Gitleaks + Trivy; no SonarQube/SBOM/Cosign |
| 09 | Artifact management | Not started | No artifact store |
| 10 | Environment management | Partial | One local environment |
| 11 | Deployment management | Partial | Compose + blue-green; no promotion |
| 12 | Release management | Not started | No tags/release notes/approvals |
| 13 | Rollback management | Partial | Deploy auto-reverts on failed verify; rollback script |
| 14 | Reverse proxy management | Partial | Nginx loopback; no TLS |
| 15 | Monitoring | Partial | Prometheus + node exporter; missing cAdvisor/Postgres exporter |
| 16 | Observability | Done | Grafana dashboards; Loki + Promtail centralized logs |
| 17 | Alert management | Done | Alertmanager + Blackbox probes; firing and resolved notifications verified |
| 18 | Backup and recovery | Partial | Tested backup/restore scripts; no Restic/schedule |
| 19 | Platform management | In progress | M1 shell, M2 platform API (JWT/RBAC/health/summary), M3 dashboard+login+Nginx /api proxy, M4 complete. M5 in progress: Containers + Infrastructure pages live (real Podman/Prometheus data); remaining M5 modules pending |
| 20 | Audit and reporting | Partial | Jenkins history, release log |

## Recently completed and verified

- Alerting: Alertmanager + Blackbox probes, 6 alert rules, webhook sink;
  firing and resolved notifications verified end to end.
- Centralized logging: Loki + Promtail via journald, Grafana datasource and
  logs dashboard, 7-day retention (~115 MB memory).
- Blue-green deploy/rollback with a separate candidate port and release log.
- Nginx configuration repaired; all services bound to loopback.
- Backup and restore tooling with a successful scratch-database restore test.
- Phase 13 readiness audit documented.
- Jenkins, Gitea, API, monitoring all verified running.

## Known open items

1. Jenkins deploys `forgeops-task-api:0.1.0`, not the image it builds.
2. Jenkins home is under `/tmp`.
3. No Alertmanager, so alerts cannot notify anyone.
4. 45.75 GB of reclaimable images.
5. Documentation status inconsistencies listed in the project audit.
