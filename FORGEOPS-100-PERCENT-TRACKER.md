# ForgeOps 100% Completion Tracker

Baseline: `main` at `cbf6011` (2026-12-20). Baseline evidence: Platform API
`134 passed, 1 skipped`; web `99 passed` across 18 files; rootless Podman
runtime verified. Baseline audit:
[`docs/reports/forgeops-spec-compliance-2026-12-20.md`](docs/reports/forgeops-spec-compliance-2026-12-20.md).

Master specification references use the section numbers of the ForgeOps Master
Development Prompt (for example `§8 MOD-04`, `§9`, `§10.2`, `§20`).

## Status legend

`NOT STARTED` · `PLANNED` · `IN PROGRESS` · `IMPLEMENTED` · `TESTING` ·
`VERIFIED` · `DOCUMENTED` · `COMPLETED` · `BLOCKED`

A requirement is `COMPLETED` only when it satisfies all ten validation
conditions in `FORGEOPS-FINAL-ACCEPTANCE-PLAN.md`. Anything less is reported
honestly with the highest status actually earned.

## How to update this file

1. Change the status only after the supporting evidence exists.
2. Fill the evidence, security and documentation columns with real references
   (test name, log path, command output, document section).
3. Record the acceptance result as `PASS`, `FAIL`, or `PENDING`.
4. Never downgrade a row silently: add a dated note in the Notes column.
5. Keep the summary counts in sync (one row per requirement ID).

## Summary

| Workstream | Requirements | Completed | In progress | Not started |
|---|---|---|---|---|
| WS01 Core platform | 8 | 3 | 4 | 1 |
| WS02 Application modules | 20 | 4 | 15 | 1 |
| WS03 Source management | 9 | 2 | 0 | 7 |
| WS04 CI/CD and builds | 14 | 3 | 2 | 9 |
| WS05 Podman and registry | 14 | 8 | 3 | 3 |
| WS06 Deployment and rollback | 17 | 5 | 9 | 3 |
| WS07 DevSecOps and supply chain | 12 | 8 | 3 | 1 |
| WS08 Monitoring, logging, alerting | 16 | 8 | 5 | 3 |
| WS09 Backup and disaster recovery | 10 | 4 | 6 | 0 |
| WS10 AI provider integration | 20 | 15 | 0 | 5 |
| WS11 Advanced engineering intelligence | 12 | 2 | 0 | 10 |
| WS12 Authentication, security, governance | 20 | 13 | 6 | 1 |
| WS13 UI/UX and responsive design | 14 | 11 | 1 | 2 |
| WS14 Documentation and learning references | 11 | 1 | 6 | 4 |
| WS15 Testing and integration validation | 23 | 10 | 10 | 3 |
| WS16 Kubernetes readiness and migration | 16 | 0 | 2 | 14 |
| **Total** | **236** | **97** | **72** | **67** |

"In progress" includes rows at IMPLEMENTED, IN PROGRESS, TESTING, VERIFIED or
DOCUMENTED but not yet COMPLETED. Counts are the baseline at M00 and are
recomputed whenever rows change.

---

## WS01 - Core platform architecture (§7)

| ID | Spec ref | Requirement | Status | Implementation location | Test evidence | Security verification | Documentation | Acceptance | Notes / remaining scope |
|---|---|---|---|---|---|---|---|---|---|
| CP-01 | §7 | Six logical layers (presentation, API, business logic, integration, persistence, infrastructure) | IMPLEMENTED | `apps/web`, `apps/platform-api/app`, `containers/` | Backend and web suites | RBAC in `deps.py` | `docs/architecture.md` | PENDING | Business-logic layer is thin: routers call adapters directly; introduce services as modules grow |
| CP-02 | §7 | Modular structure, no monolithic single-file application | COMPLETED | 19 routers, 6 adapters, models/repositories split | Code review | n/a | `docs/architecture.md` | PASS (baseline) | Keep modules independent as new work lands |
| CP-03 | §7 | Centralized configuration | COMPLETED | `apps/platform-api/app/config.py` | `test_config.py` | Secrets from env only | `docs/platform-api.md` | PASS (baseline) | - |
| CP-04 | §7 | Database migrations | COMPLETED | `app/migrate.py`, `migrations/` | `test_database.py` | n/a | `docs/platform-api.md` | PASS (baseline) | - |
| CP-05 | §7 | Structured logging | IN PROGRESS | `logging.getLogger` in `db.py`, `actions.py`, `adapters/base.py` | Unit tests | No secrets logged | `docs/platform-api.md` | PENDING | Standard-library logging; add structured (JSON) fields, request IDs, and log-level configuration |
| CP-06 | §7 | Asynchronous background tasks where appropriate | NOT STARTED | - | - | - | missing | PENDING | Needed for long scans, AI calls, and release jobs |
| CP-07 | §7 | Meaningful exception handling | IMPLEMENTED | Adapters, actions, API error envelope | Adapter and action tests | Sanitized messages | `docs/platform-api.md` | PENDING | Consolidate into typed domain errors |
| CP-08 | §7 | Persistence for users, projects, config, pipeline/build/deployment/release/security/AI/audit records | IN PROGRESS | `models.py`, `repositories.py` | `test_users.py`, `test_audit.py` | n/a | `docs/platform-api.md` | PENDING | Users, config and audit persist; projects, pipeline/build/deployment/release records, security findings and AI usage are read live from upstream services, not stored |

---

## WS02 - The 20 application modules (§8)

| ID | Spec ref | Requirement | Status | Implementation location | Test evidence | Security verification | Documentation | Acceptance | Notes / remaining scope |
|---|---|---|---|---|---|---|---|---|---|
| MOD-01 | §8 MOD-01 | Dashboard with real platform data | IN PROGRESS | `apps/web/src/pages/DashboardPage.tsx`, `routers/summary.py` | `portal-smoke.test.tsx` | Auth required | `docs/ui-plan.md` | PENDING | Add pending approvals, security findings, release status, resource utilization, recent activity, filtering |
| MOD-02 | §8 MOD-02 | Projects management | COMPLETED | `ProjectsPage.tsx`, `routers/projects.py`, `services/projects.py` | `test_projects.py` (7), `projects.test.tsx` (5) | Developer+ writes, viewer reads, audited | `docs/platform-api.md`, `docs/ui-plan.md` | PASS | CRUD, archive/restore, history, unique slug, future-project identity ready |
| MOD-03 | §8 MOD-03 | Source Control module | IN PROGRESS | `SourceControlPage.tsx`, `routers/source_control.py`, `adapters/gitea.py` | `source-control.test.tsx` | Auth required | `docs/gitea.md` | PENDING | Branches, commits, PRs, webhooks, registration, status detail |
| MOD-04 | §8 MOD-04 | CI/CD Pipelines module | IN PROGRESS | `PipelinesPage.tsx`, `routers/pipelines.py`, `adapters/jenkins.py` | `pipelines.test.tsx` | Jenkins token server-side only | `docs/jenkins.md` | PENDING | Create/trigger pipelines, stages, logs, test results, history, retry |
| MOD-05 | §8 MOD-05 | Build Management module | IN PROGRESS | `BuildsPage.tsx` (same jobs endpoint) | Smoke test | n/a | `docs/jenkins.md` | PENDING | Build history, metadata, artifacts, duration, logs, traceability, reproducibility |
| MOD-06 | §8 MOD-06 | Container Management module | IN PROGRESS | `ContainersPage.tsx`, `adapters/podman.py` | Smoke test | Read-only, no shell | `docs/containerization.md` | PENDING | Start/stop/restart/inspect/logs/volumes/networks through the controlled backend |
| MOD-07 | §8 MOD-07 | Registry Management module | IN PROGRESS | `RegistryPage.tsx`, `routers/registry.py` | `registry.test.tsx` | Read-only | `docs/containerization.md` | PENDING | Local registry service, push/pull, history, vulnerabilities, cleanup proposals, promotion |
| MOD-08 | §8 MOD-08 | Deployment Management module | IN PROGRESS | `DeploymentsPage.tsx`, `routers/releases*.py`, `actions.py` | `releases.test.tsx` (12), `test_release_actions.py` | Developer+ RBAC, confirmation, audit | `docs/platform-api.md` | PENDING | Environment/image selection, approvals, config comparison, deployment adapter abstraction |
| MOD-09 | §8 MOD-09 | Release Management module | COMPLETED | `ReleasesPage.tsx` passport section | `test_release_passports.py`, `releases.test.tsx` | RBAC enforced | `docs/platform-api.md` | PASS | Evidence recorded via API/UI; automated collection from Jenkins is a later enhancement |
| MOD-10 | §8 MOD-10 | Rollback Management module | IN PROGRESS | `RollbackPage.tsx`, `routers/release_actions.py` | `releases.test.tsx`, `test_release_actions.py` | Developer+ RBAC, explicit confirm, audit | `docs/platform-api.md` | PENDING | Eligibility rules, database-migration planning, approval workflow, rollback evidence record |
| MOD-11 | §8 MOD-11 | Security Center module | IN PROGRESS | `SecurityPage.tsx`, `routers/security.py` | `security.test.tsx` | Read-only report metadata | `docs/security.md` | PENDING | SBOM, signature verification, policy evaluation, findings history, risk, remediation |
| MOD-12 | §8 MOD-12 | Infrastructure Management module | COMPLETED | `InfrastructurePage.tsx`, `routers/infrastructure.py` | Backend + smoke tests | Auth required | `docs/platform-api.md` | PASS (baseline) | Extend as capacity/inventory grows |
| MOD-13 | §8 MOD-13 | Monitoring module | IN PROGRESS | `MonitoringPage.tsx`, `routers/monitoring.py`, `adapters/prometheus.py` | `monitoring.test.tsx` | Auth required | `docs/monitoring.md` | PENDING | Charts, historical queries, container metrics |
| MOD-14 | §8 MOD-14 | Centralized Logging module | IN PROGRESS | `LogsPage.tsx`, `routers/logs.py`, `adapters/loki.py` | `logs.test.tsx` | Auth required | `docs/logging.md` | PENDING | Time-range selection, filters, access control to sensitive logs, redaction |
| MOD-15 | §8 MOD-15 | Alert Management module | IN PROGRESS | `AlertsPage.tsx`, `routers/alerts.py`, `adapters/alertmanager.py` | `alerts.test.tsx` | Auth required | `docs/alerting.md` | PENDING | Acknowledgement, resolution tracking, notification/routing configuration |
| MOD-16 | §8 MOD-16 | Backup and Recovery module | IN PROGRESS | `BackupPage.tsx`, `routers/backup.py`, `scripts/backup.sh`, `restore.sh` | `backup.test.tsx`, shell review | File mode 600 for env | `docs/backup-restore.md` | PENDING | Restic, execution/restore from portal, verified recovery |
| MOD-17 | §8 MOD-17 | User Management module | IN PROGRESS | `UsersPage.tsx`, `routers/users.py` | `users.test.tsx` (5) | Admin-only, backend-enforced | `docs/platform-api.md` | PENDING | Six-role model, session management |
| MOD-18 | §8 MOD-18 | Audit Logs module | COMPLETED | `AuditPage.tsx`, `routers/audit.py` | `audit.test.tsx` (2) | Admin-only, no secrets recorded | `docs/platform-api.md` | PASS (baseline) | Add pagination when volume grows |
| MOD-19 | §8 MOD-19 | Settings module | IN PROGRESS | `SettingsPage.tsx`, `routers/settings.py` | `settings.test.tsx` (3) | Sanitized endpoints | `docs/ui-plan.md` | PENDING | Per-integration pages with connection states, AI provider page, Kubernetes section |
| MOD-20 | §8 MOD-20 | Self-Service Developer Portal | IN PROGRESS | `SelfServicePage.tsx`, `routers/self_service.py` | `test_self_service.py` (6), `self-service.test.tsx` (5) | Developer+ request, admin decision, audited | `docs/platform-api.md` | PENDING | Projects, environments, release history, pipeline status, docs, deployment request approval; build triggering pending a verified Jenkins run |

---

## WS03 - Source management (§8 MOD-03, §2)

| ID | Spec ref | Requirement | Status | Implementation location | Test evidence | Security verification | Documentation | Acceptance | Notes |
|---|---|---|---|---|---|---|---|---|---|
| SCM-01 | §8 MOD-03 | Gitea repository listing | COMPLETED | `adapters/gitea.py`, `routers/source_control.py` | `test_source_control.py`, `source-control.test.tsx` | Auth required | `docs/gitea.md` | PASS (baseline) | - |
| SCM-02 | §8 MOD-03 | Repository registration in ForgeOps | NOT STARTED | - | - | - | missing | PENDING | Requires persistence (CP-08) |
| SCM-03 | §8 MOD-03 | Branch information | NOT STARTED | - | - | - | missing | PENDING | Gitea API supports it |
| SCM-04 | §8 MOD-03 | Commit history | NOT STARTED | - | - | - | missing | PENDING | - |
| SCM-05 | §8 MOD-03 | Pull request information where supported | NOT STARTED | - | - | - | missing | PENDING | - |
| SCM-06 | §8 MOD-03 | Webhook management | NOT STARTED | - | - | - | `docs/gitea.md` (manual) | PENDING | Today the webhook is configured manually |
| SCM-07 | §8 MOD-03 | Repository status | NOT STARTED | - | - | - | missing | PENDING | - |
| SCM-08 | §8 MOD-03 | Source configuration | NOT STARTED | - | - | - | missing | PENDING | Part of Settings integration pages |
| SCM-09 | §2 | Do not replace Git/Gitea; integrate | COMPLETED | Integration-only design | Code review | Least privilege | `docs/gitea.md` | PASS (baseline) | Keep the boundary |

---

## WS04 - CI/CD and build management (§8 MOD-04, MOD-05, MOD-06 in part)

| ID | Spec ref | Requirement | Status | Implementation location | Test evidence | Security verification | Documentation | Acceptance | Notes |
|---|---|---|---|---|---|---|---|---|---|
| CI-01 | §8 MOD-04 | Pipeline listing | COMPLETED | `PipelinesPage.tsx`, `adapters/jenkins.py` | `pipelines.test.tsx`, `test_pipelines.py` | Token server-side | `docs/jenkins.md` | PASS (baseline) | - |
| CI-02 | §8 MOD-04 | Pipeline creation and management | NOT STARTED | - | - | - | missing | PENDING | Via Jenkins API, controlled |
| CI-03 | §8 MOD-04 | Pipeline execution/trigger from portal | NOT STARTED | - | - | - | missing | PENDING | Needs RBAC + audit |
| CI-04 | §8 MOD-04 | Stage-level results | NOT STARTED | - | - | - | missing | PENDING | - |
| CI-05 | §8 MOD-04 | Build logs in portal | NOT STARTED | - | - | - | missing | PENDING | Redact secrets |
| CI-06 | §8 MOD-04 | Test results | NOT STARTED | - | - | - | missing | PENDING | - |
| CI-07 | §8 MOD-04 | Pipeline history | IN PROGRESS | Last-build fields only | `pipelines.test.tsx` | n/a | `docs/jenkins.md` | PENDING | Full build history list |
| CI-08 | §8 MOD-04 | Failure information | IN PROGRESS | Job color/result | Same | n/a | `docs/jenkins.md` | PENDING | Structured failure detail |
| CI-09 | §8 MOD-04 | Retry support | NOT STARTED | - | - | - | missing | PENDING | - |
| CI-10 | §8 MOD-04 | Webhook-based triggering | COMPLETED | Gitea webhook -> Jenkins `GenericTrigger` | Verified pipeline runs | Token credential | `docs/jenkins.md` | PASS (baseline) | Managed outside the portal |
| CI-11 | §8 MOD-04 | Secure Jenkins authentication | COMPLETED | Env/token, server-side only | Code review | No frontend exposure | `docs/jenkins.md` | PASS (baseline) | - |
| CI-12 | §8 MOD-05 | Build metadata, artifacts, commit traceability | NOT STARTED | - | - | - | missing | PENDING | - |
| CI-13 | §8 MOD-05 | Dependency information | NOT STARTED | - | - | - | missing | PENDING | - |
| CI-14 | §8 MOD-05 | Build reproducibility metadata | NOT STARTED | - | - | - | missing | PENDING | - |

---

## WS05 - Podman and local registry (§8 MOD-06, MOD-07, §4)

| ID | Spec ref | Requirement | Status | Implementation location | Test evidence | Security verification | Documentation | Acceptance | Notes |
|---|---|---|---|---|---|---|---|---|---|
| REG-01 | §8 MOD-07 | Local container registry service | COMPLETED | `containers/compose.yml` (registry service) | Live catalog query 2026-12-20 | Loopback only | `docs/platform-api.md` | PASS | distribution registry:2 with persistent volume |
| REG-02 | §8 MOD-07 | Image push and pull | COMPLETED | Registry HTTP API + documented client workflow | Live podman push of forgeops/task-api:0.1.0 | Local only | `docs/platform-api.md` | PASS | podman tag/push verified |
| REG-03 | §8 MOD-07 | Image management interface | COMPLETED | `RegistryPage.tsx` | `registry.test.tsx` (6) | Viewer read-only | `docs/ui-plan.md` | PASS | Repositories, tags, metadata, promotion and proposals |
| REG-04 | §8 MOD-07 | Tag management | IN PROGRESS | Tags displayed per image | `registry.test.tsx` | Read-only | Same | PENDING | No tag create/delete |
| REG-05 | §8 MOD-07 | Image history | IN PROGRESS | Manifest metadata endpoint | `registry.test.tsx` | n/a | `docs/platform-api.md` | PENDING | Digest/media type/size/layers/created; no full history chain |
| REG-06 | §8 MOD-07 | Image size metadata | COMPLETED | Registry table | `registry.test.tsx` | n/a | `docs/containerization.md` | PASS (baseline) | - |
| REG-07 | §8 MOD-07 | Image vulnerability information | IN PROGRESS | - | - | - | `docs/security.md` | PENDING | Trivy evidence is registry-wide; per-image linkage pending |
| REG-08 | §8 MOD-07 | Image cleanup proposals | COMPLETED | `GET /api/v1/registry/cleanup-proposals` | `test_cleanup_proposals_never_delete` | No deletion path | `docs/platform-api.md` | PASS | Heuristic, labelled, capped |
| REG-09 | §8 MOD-07 | Image promotion between environments | COMPLETED | `RegistryAdapter.promote`, `POST /promotions` | `test_promotion_copies_the_manifest`, live promotion | Developer+, audited | `docs/platform-api.md` | PASS | Server-side manifest copy |
| REG-10 | §8 MOD-07 | No automatic image deletion without authorization | COMPLETED | Deletion intentionally absent | `registry.test.tsx` asserts no delete control | Proposal-only | `docs/platform-api.md` | PASS | Explicit authorization would be required to add deletion |
| REG-11 | §8 MOD-06 | Container start/stop/restart | NOT STARTED | - | - | - | missing | PENDING | Controlled operations only |
| REG-12 | §8 MOD-06 | Container inspect and logs | NOT STARTED | - | - | - | missing | PENDING | Redact secrets |
| REG-13 | §8 MOD-06 | Volume and network information | NOT STARTED | - | - | - | missing | PENDING | - |
| REG-14 | §8 MOD-06 | No arbitrary unauthenticated shell execution | COMPLETED | `actions.py` argv-list runner, gated | `test_release_actions.py` | RBAC + allow-list scripts | `docs/platform-api.md` | PASS (baseline) | Keep this invariant for all new operations |

---

## WS06 - Deployment and rollback (§8 MOD-08, MOD-10, §14 Phase 10)

| ID | Spec ref | Requirement | Status | Implementation location | Test evidence | Security verification | Documentation | Acceptance | Notes |
|---|---|---|---|---|---|---|---|---|---|
| DEP-01 | §8 MOD-08 | Environment selection | NOT STARTED | - | - | - | missing | PENDING | Only the local environment exists today |
| DEP-02 | §8 MOD-08 | Deployment configuration | IN PROGRESS | Compose + `deployment/` assets | Manual verification | n/a | `docs/containerization.md` | PENDING | Per-project deployment config |
| DEP-03 | §8 MOD-08 | Image selection for deployment | IN PROGRESS | Deploy dialog version field | `releases.test.tsx` | Validated input | `docs/platform-api.md` | PENDING | Select from registry inventory |
| DEP-04 | §8 MOD-08 | Deployment execution | COMPLETED | `actions.py`, `scripts/deploy.sh` | `test_release_actions.py` + stub scripts | Single-flight, audit | `docs/platform-api.md` | PASS (baseline) | Live script run intentionally not executed |
| DEP-05 | §8 MOD-08 | Deployment status | IMPLEMENTED | Release history view | `releases.test.tsx` | n/a | `docs/platform-api.md` | PENDING | Add in-flight/queued status |
| DEP-06 | §8 MOD-08 | Health verification after deploy | COMPLETED | `scripts/deploy.sh` health check | Stub + documented run | Fails closed | `docs/containerization.md` | PASS (baseline) | - |
| DEP-07 | §8 MOD-08 | Deployment history | COMPLETED | `deployment/releases.log` + UI | `releases.test.tsx` | Auth required | `docs/platform-api.md` | PASS (baseline) | - |
| DEP-08 | §8 MOD-08 | Configuration comparison | NOT STARTED | - | - | - | missing | PENDING | Feeds What-If (INT-05) |
| DEP-09 | §8 MOD-08 | Deployment approvals workflow | IN PROGRESS | Confirmation checkbox | `releases.test.tsx` | Explicit confirm | `docs/platform-api.md` | PENDING | Multi-role approval if required |
| DEP-10 | §8 MOD-08 | Deployment adapter architecture (Podman now, Kubernetes later) | IN PROGRESS | `ScriptActionRunner` only | `test_release_actions.py` | Gated execution | `docs/platform-api.md` | PENDING | Define adapter interface and a Kubernetes adapter stub |
| DEP-11 | §8 MOD-10 | Previous release identification | IMPLEMENTED | Release log parsing | `test_releases.py` | n/a | `docs/platform-api.md` | PENDING | Eligibility rules still missing |
| DEP-12 | §8 MOD-10 | Rollback eligibility | NOT STARTED | - | - | - | missing | PENDING | - |
| DEP-13 | §8 MOD-10 | Rollback execution | COMPLETED | `routers/release_actions.py` | `test_release_actions.py` | Developer+, confirm, audit | `docs/platform-api.md` | PASS (baseline) | - |
| DEP-14 | §8 MOD-10 | Rollback health verification | COMPLETED | `scripts/rollback.sh` | Documented run + stub | Fails closed | `docs/containerization.md` | PASS (baseline) | - |
| DEP-15 | §8 MOD-10 | Rollback history and evidence | IN PROGRESS | Release log | `releases.test.tsx` | Audit `release.rollback` | `docs/platform-api.md` | PENDING | Structured evidence record |
| DEP-16 | §8 MOD-10 | Database migration compatibility planning | IN PROGRESS | Documented caution only | - | n/a | `docs/backup-restore.md` | PENDING | Pre-rollback DB check/compatibility matrix |
| DEP-17 | §8 MOD-10 | Explicit human approval before rollback | IN PROGRESS | Checkbox dialog | `releases.test.tsx` | Enforced confirm boolean | `docs/platform-api.md` | PENDING | Consider recorded approver identity |

---

## WS07 - DevSecOps and supply chain (§8 MOD-11, §6)

| ID | Spec ref | Requirement | Status | Implementation location | Test evidence | Security verification | Documentation | Acceptance | Notes |
|---|---|---|---|---|---|---|---|---|---|
| SEC-01 | §8 MOD-11 | Trivy image scanning | COMPLETED | Jenkins stage, `scripts/security-scan.sh` | Pipeline runs | Report metadata only | `docs/security.md` | PASS (baseline) | - |
| SEC-02 | §8 MOD-11 | Gitleaks secret detection | COMPLETED | `security/gitleaks.toml`, pipeline | Scan log | No leaks reported | `docs/security.md` | PASS (baseline) | - |
| SEC-03 | §6 | Syft SBOM generation | IN PROGRESS | `POST /api/v1/security/sbom` (Syft runner) | `test_supply_chain.py` with a stub Syft | argv list, shell=False, sanitized | `docs/platform-api.md` | PENDING | Live run pending the Syft binary; absent tool reported as 503 |
| SEC-04 | §6 | Cosign image signing | IN PROGRESS | Cosign verification integration | Stub Cosign tests | Local public key only | `docs/platform-api.md` | PENDING | Signing needs Cosign plus a key pair; verification path is implemented |
| SEC-05 | §8 MOD-11 | Signature verification | IN PROGRESS | `POST /api/v1/security/verify-signature` | Stub Cosign success/failure | Developer+, audited | `docs/platform-api.md` | PENDING | Live verification pending Cosign binary and key |
| SEC-06 | §6 | SonarQube only if resources allow | NOT STARTED | - | - | - | missing | PENDING | Optional; assess last |
| SEC-07 | §8 MOD-11 | Security reports in portal | COMPLETED | `SecurityPage.tsx` | `security.test.tsx` | Sanitized metadata | `docs/security.md` | PASS (baseline) | - |
| SEC-08 | §8 MOD-11 | Security policy results | COMPLETED | `services/release_policy.py` | `test_passport_evaluation_is_idempotent` | Deterministic severities | `docs/platform-api.md` | PASS | Passport evidence policy |
| SEC-09 | §8 MOD-11 | Findings history | COMPLETED | `security_findings` table | `test_supply_chain.py` | Admin/developer reads | `docs/platform-api.md` | PASS | Persisted findings history |
| SEC-10 | §8 MOD-11 | Risk classification | COMPLETED | Severity map per evidence kind | Evaluation test asserts critical/high | n/a | `docs/platform-api.md` | PASS | Explainable, fixed severities |
| SEC-11 | §8 MOD-11 | Remediation tracking | COMPLETED | `PATCH /api/v1/security/findings/{id}` | `test_findings_require_auth_and_remediation` | Developer+, audited | `docs/platform-api.md` | PASS | Remediated/accepted with actor and note |
| SEC-12 | §8 MOD-11 | Never fabricate scan evidence | COMPLETED | Report-driven display | `security.test.tsx` | n/a | `docs/security.md` | PASS (baseline) | Keep for all new scan views |

---

## WS08 - Monitoring, logging and alerting (§8 MOD-12..15, §14 Phases 12-14)

| ID | Spec ref | Requirement | Status | Implementation location | Test evidence | Security verification | Documentation | Acceptance | Notes |
|---|---|---|---|---|---|---|---|---|---|
| OBS-01 | §8 MOD-13 | Prometheus metrics | COMPLETED | `containers/monitoring`, `adapters/prometheus.py` | Live query 11 targets up | Auth required in API | `docs/monitoring.md` | PASS (baseline) | - |
| OBS-02 | §8 MOD-13 | Node Exporter | COMPLETED | Monitoring compose | Live `:9100` 200 | n/a | `docs/monitoring.md` | PASS (baseline) | - |
| OBS-03 | §8 MOD-13 | Application metrics | COMPLETED | Task API `/metrics` | Live 200 | n/a | `docs/monitoring.md` | PASS (baseline) | - |
| OBS-04 | §8 MOD-13 | Container metrics where supported | NOT STARTED | - | - | - | missing | PENDING | cAdvisor or equivalent assessment |
| OBS-05 | §8 MOD-13 | Historical metrics and charts | NOT STARTED | - | - | - | missing | PENDING | Prometheus range queries + UI |
| OBS-06 | §8 MOD-14 | Loki + Promtail collection | COMPLETED | Monitoring compose | Live `:3100/ready` 200 | n/a | `docs/logging.md` | PASS (baseline) | - |
| OBS-07 | §8 MOD-14 | Log search in portal | COMPLETED | `LogsPage.tsx`, `adapters/loki.py` | `logs.test.tsx` | Auth required | `docs/logging.md` | PASS (baseline) | - |
| OBS-08 | §8 MOD-14 | Time-range selection | COMPLETED | `LogsPage.tsx`, `routers/logs.py`, `adapters/loki.py` | `logs.test.tsx`, `test_logs.py` | Bounded 5-1440 minutes | `docs/logging.md` | PASS | Time range selectable and validated |
| OBS-09 | §8 MOD-14 | Access controls on sensitive logs | IN PROGRESS | Any authenticated role can query | - | Coarse | `docs/logging.md` | PENDING | Decide per-role log visibility |
| OBS-10 | §8 MOD-14 | Secret redaction in logs | IN PROGRESS | Collector/config level only | - | Partial | `docs/logging.md` | PENDING | Document and test redaction |
| OBS-11 | §8 MOD-15 | Alertmanager integration | COMPLETED | `adapters/alertmanager.py` | `alerts.test.tsx` | Auth required | `docs/alerting.md` | PASS (baseline) | - |
| OBS-12 | §8 MOD-15 | Acknowledgement and resolution tracking | NOT STARTED | - | - | - | missing | PENDING | Never mark resolved without verification |
| OBS-13 | §8 MOD-15 | Notification configuration/routing | IN PROGRESS | Alertmanager config files | - | n/a | `docs/alerting.md` | PENDING | UI + safe config editing |
| OBS-14 | §14 P14 | Alert rules | COMPLETED | Monitoring config | Rule tests documented | n/a | `docs/alerting.md` | PASS (baseline) | - |
| OBS-15 | §14 P14 | Reliability dashboards | IN PROGRESS | Grafana dashboard provisioning | Manual check | n/a | `docs/monitoring.md` | PENDING | Expand for SLO-style views |
| OBS-16 | §14 P14 | Failure detection | IN PROGRESS | Alerts + health endpoints | Live alerts | n/a | `docs/alerting.md` | PENDING | Add service-health checks and alert history |

---

## WS09 - Backup and disaster recovery (§8 MOD-16, §6)

| ID | Spec ref | Requirement | Status | Implementation location | Test evidence | Security verification | Documentation | Acceptance | Notes |
|---|---|---|---|---|---|---|---|---|---|
| BKP-01 | §6 | Restic integration | IN PROGRESS | `services/restic.py`, `routers/restic_backup.py` | `test_restic.py` (7, stub restic) | Password by file only | `docs/platform-api.md` | PENDING | Live run pending the restic binary |
| BKP-02 | §8 MOD-16 | Backup automation | COMPLETED | `scripts/backup.sh` + Restic runner | Existing verified run, restic stub tests | No secrets archived | `docs/backup-restore.md` | PASS | Scheduling remains manual |
| BKP-03 | §8 MOD-16 | Backup history | COMPLETED | `routers/backup.py`, `BackupPage.tsx` | `backup.test.tsx` | Auth required | `docs/backup-restore.md` | PASS (baseline) | - |
| BKP-04 | §8 MOD-16 | Retention configuration | COMPLETED | `BACKUP_RETENTION` in script | Shell review | Never removes newest | `docs/backup-restore.md` | PASS (baseline) | Restic retention later |
| BKP-05 | §8 MOD-16 | Restore planning | IN PROGRESS | `scripts/restore.sh`, restore-plan endpoint | Stub dry-run test | Target bounded to restore root | `docs/platform-api.md` | PENDING | Live plan pending restic |
| BKP-06 | §8 MOD-16 | Restore execution from portal | IN PROGRESS | `POST /restore` in `BackupPage.tsx` | `backup.test.tsx` confirmation test | Admin + strict confirm + audit | `docs/platform-api.md` | PENDING | Live restore pending restic |
| BKP-07 | §8 MOD-16 | Recovery verification | IN PROGRESS | `restic check` endpoint | Stub check test | n/a | `docs/platform-api.md` | PENDING | Full recovery drill still required |
| BKP-08 | §8 MOD-16 | Include app data, DB, config, deployment metadata | IN PROGRESS | Custom backup script + configurable Restic paths | Manifest review | n/a | `docs/backup-restore.md` | PENDING | Restic path set must be configured per environment |
| BKP-09 | §8 MOD-16 | Never delete backups without approval | COMPLETED | Retention policy | Review | Keeps newest | `docs/backup-restore.md` | PASS (baseline) | - |
| BKP-10 | §8 MOD-16 | A backup is not verified until recovery is tested | IN PROGRESS | - | - | - | `docs/backup-restore.md` | PENDING | No dated restore drill yet; do not claim verified recovery |

---

## WS10 - AI provider integration (§9)

| ID | Spec ref | Requirement | Status | Implementation location | Test evidence | Security verification | Documentation | Acceptance | Notes |
|---|---|---|---|---|---|---|---|---|---|
| AI-01 | §9 | Provider-adapter architecture (OpenAI, Anthropic, Gemini, OpenAI-compatible) | COMPLETED | `app/adapters/ai/` | `test_ai_adapters.py` (6) | Key server-side only | `docs/platform-api.md` | PASS | OpenAI, OpenAI-compatible, Anthropic and Gemini adapters |
| AI-02 | §9 | AI Provider Configuration page | COMPLETED | `SettingsPage.tsx`, `routers/ai_settings.py` | `settings.test.tsx` | Admin-only | `docs/ui-plan.md`, `docs/platform-api.md` | PASS | Provider, endpoint, model, key, enable, timeout, masked hint |
| AI-03 | §9 | Provider selection and endpoint/model fields | COMPLETED | `models.py`, `routers/ai_settings.py` | `test_ai_settings.py` | Endpoint validated, no embedded credentials | `docs/platform-api.md` | PASS | - |
| AI-04 | §9 | API key entry and replacement | COMPLETED | `routers/ai_settings.py` | `test_key_is_kept_when_omitted_and_cleared_when_empty` | Write-only field | `docs/platform-api.md` | PASS | Replace by new value; empty string clears |
| AI-05 | §9 | Encrypted API key storage at rest | COMPLETED | `app/secrets.py`, migration 002 | `test_saved_key_is_masked_and_encrypted_at_rest` | Fernet AES + HMAC | `docs/security.md` | PASS | Key derived from AI secret or JWT secret |
| AI-06 | §9 | Never return full API keys to frontend | COMPLETED | `routers/ai_settings.py` | `test_saved_key_is_masked_and_encrypted_at_rest` | Masked hint only | `docs/platform-api.md` | PASS | - |
| AI-07 | §9 | Never log or expose keys | COMPLETED | `routers/ai_settings.py` | Canary assertion in `test_saved_key_is_masked_and_encrypted_at_rest` | No key in responses/logs | `docs/security.md` | PASS | - |
| AI-08 | §9 | Admin-only access to AI configuration | COMPLETED | `routers/ai_settings.py` | `test_ai_settings_are_admin_only` | 403 for developer/viewer | `docs/platform-api.md` | PASS | - |
| AI-09 | §9 | Connection test | COMPLETED | `routers/ai_settings.py` | `test_connection_test_success...`, failure/timeout tests | Sanitized errors | `docs/platform-api.md` | PASS | - |
| AI-10 | §9 | Model test | COMPLETED | `routers/ai_settings.py` | Reply model echoed and validated | n/a | `docs/platform-api.md` | PASS | Model test shares the connection-test endpoint |
| AI-11 | §9 | Enable/disable and request timeout | COMPLETED | `models.py`, `routers/ai_settings.py` | `test_enabling_requires_a_stored_key`, invalid timeout | 1-120s bound | `docs/platform-api.md` | PASS | - |
| AI-12 | §9 | Usage and token tracking | COMPLETED | `ai_request_log` table, history table in `SettingsPage.tsx` | Usage assertions in `test_ai_settings.py`, `settings.test.tsx` | No prompt content stored | `docs/platform-api.md` | PASS | Token counts persisted and displayed |
| AI-13 | §9 | Request and error history | COMPLETED | `AiRepository.recent_requests`, `GET /history` | `test_request_history_lists_recent_attempts` | Sanitized detail only | `docs/platform-api.md` | PASS | Request and error history in the portal |
| AI-14 | §9 | Rate-limit handling | COMPLETED | `adapters/ai/base.py` check_response | `test_rate_limit_includes_retry_after` | No provider body returned | `docs/platform-api.md` | PASS | 429 surfaces the Retry-After hint; no automatic retry by design |
| AI-15 | §9 A | Pipeline Intelligence | NOT STARTED | - | - | - | missing | PENDING | Explain failures, logs, tests |
| AI-16 | §9 B | Change Impact Intelligence (AI explanation) | NOT STARTED | - | - | - | missing | PENDING | Deterministic analysis first (INT-01) |
| AI-17 | §9 C | Release Intelligence | NOT STARTED | - | - | - | missing | PENDING | Evidence-based only |
| AI-18 | §9 D | Deployment Safety Intelligence | NOT STARTED | - | - | - | missing | PENDING | - |
| AI-19 | §9 E/F/G | Infrastructure, security report and knowledge assistant | NOT STARTED | - | - | - | missing | PENDING | Three features, tracked together here |
| AI-20 | §9 | AI never executes sensitive operations; platform works without AI | COMPLETED | Adapter has no action-runner access | `test_ai_isolation.py`, `test_platform_keeps_working_when_ai_is_unreachable` | AI cannot execute actions by design | `docs/security.md` | PASS | Import guard plus degradation test |

---

## WS11 - Advanced engineering intelligence (§10)

| ID | Spec ref | Requirement | Status | Implementation location | Test evidence | Security verification | Documentation | Acceptance | Notes |
|---|---|---|---|---|---|---|---|---|---|
| INT-01 | §10.1 | Change Impact Intelligence | NOT STARTED | - | - | - | missing | PENDING | Deterministic dependency analysis first |
| INT-02 | §10.2 | Release Evidence Passport | COMPLETED | `routers/release_passports.py`, `ReleasesPage.tsx` | `test_release_passports.py` (7), `releases.test.tsx` | Developer+ writes, audited | `docs/platform-api.md` | PASS | Ten evidence kinds, missing list, image/commit trace |
| INT-03 | §10.3 | Release Intelligence Engine | NOT STARTED | - | - | - | missing | PENDING | Explainable readiness, no arbitrary scores |
| INT-04 | §10.4 | Deployment Safety Guardian | NOT STARTED | - | - | - | missing | PENDING | Resource/health/DB/dependency/rollback checks |
| INT-05 | §10.5 | Deployment What-If Analysis | NOT STARTED | - | - | - | missing | PENDING | Verified vs possible risks |
| INT-06 | §10.6 | Infrastructure Digital Twin | NOT STARTED | - | - | - | missing | PENDING | From live inventory, not a static diagram |
| INT-07 | §10.7 | Environment Drift Detection | NOT STARTED | - | - | - | missing | PENDING | Never auto-remediate |
| INT-08 | §10.8 | Failure Replay Laboratory | NOT STARTED | - | - | - | missing | PENDING | Sanitized evidence capture |
| INT-09 | §10.9 | Engineering Memory System | NOT STARTED | - | - | - | missing | PENDING | Confirmed vs suggested separation |
| INT-10 | §10.10 | Resource-Aware DevOps Engine | COMPLETED | `services/resources.py`, `routers/intelligence.py` | `test_intelligence.py` (4), `self-service.test.tsx` | Read-only host metrics | `docs/platform-api.md` | PASS | Deterministic thresholds with reasons; blocks requests when exhausted |
| INT-11 | §10.11 | Engineering Sandbox | NOT STARTED | - | - | - | missing | PENDING | Isolated; no host failure injection |
| INT-12 | §10.12 | SafeOps Intelligence Engine | NOT STARTED | - | - | - | missing | PENDING | Umbrella with approval + verification |

---

## WS12 - Authentication, security and governance (§12, §17)

| ID | Spec ref | Requirement | Status | Implementation location | Test evidence | Security verification | Documentation | Acceptance | Notes |
|---|---|---|---|---|---|---|---|---|---|
| GOV-01 | §12 | Secure authentication | COMPLETED | `routers/auth.py`, `security.py` | `test_auth.py` | JWT, lockout | `docs/security.md` | PASS (baseline) | - |
| GOV-02 | §12 | Role-based authorization | COMPLETED | `deps.py` | Authz tests | Backend-enforced | `docs/platform-api.md` | PASS (baseline) | - |
| GOV-03 | §12 | Password hashing | COMPLETED | `security.py` | `test_auth.py` | Bcrypt-class hashing | `docs/security.md` | PASS (baseline) | - |
| GOV-04 | §12 | Session security | COMPLETED | `security.py`, `deps.py`, `routers/auth.py`, `Topbar.tsx` | `test_session_revocation.py` (3), `app.test.tsx` | jti revocation checked on every request | `docs/platform-api.md` | PASS | Logout revokes server-side; expiry redirects via 401. No session list yet |
| GOV-05 | §12 | API authentication | COMPLETED | Bearer dependency | Backend tests | - | `docs/platform-api.md` | PASS (baseline) | - |
| GOV-06 | §12 | Input validation | COMPLETED | Pydantic models | Validation tests | - | `docs/platform-api.md` | PASS (baseline) | - |
| GOV-07 | §12 | Secure database access | COMPLETED | SQLAlchemy, parameterized | `test_database.py` | No raw SQL concatenation found | `docs/platform-api.md` | PASS (baseline) | - |
| GOV-08 | §12 | Secret management | IN PROGRESS | Env vars, gitignored `.env` mode 600 | Gitleaks clean | - | `docs/security.md` | PENDING | Optional external secret backend |
| GOV-09 | §12 | Encryption for sensitive configuration | NOT STARTED | - | - | - | missing | PENDING | Required for AI keys |
| GOV-10 | §12 | Audit logging | COMPLETED | `routers/audit.py`, audit table | `test_audit.py` | No secrets recorded | `docs/platform-api.md` | PASS (baseline) | Extend with new sensitive actions |
| GOV-11 | §12 | Rate limiting where appropriate | IN PROGRESS | Login failure lockout (429) | `test_auth.py` | - | `docs/security.md` | PENDING | General API rate limiting |
| GOV-12 | §12 | Secure integration credentials | IN PROGRESS | Env/token per adapter | Code review | Server-side only | `docs/security.md` | PENDING | Settings-managed credentials with states |
| GOV-13 | §12 | Container security | IN PROGRESS | Rootless Podman, read-only mounts | Compose config | Non-root where possible | `docs/containerization.md` | PENDING | Image signing and SBOM |
| GOV-14 | §12 | Least-privilege execution | COMPLETED | Rootless, allow-listed action scripts | `test_release_actions.py` | Gated | `docs/security.md` | PASS (baseline) | - |
| GOV-15 | §12 | Safe error handling | COMPLETED | Sanitized error envelope | Tests | No stack traces to clients | `docs/platform-api.md` | PASS (baseline) | - |
| GOV-16 | §8 MOD-17 | Six-role model (Super Admin, Admin, DevOps, Developer, Security, Auditor) | IN PROGRESS | 3 roles: admin, developer, viewer | `test_users.py` | Backend-enforced | `docs/platform-api.md` | PENDING | Map to spec roles with a migration |
| GOV-17 | §12 | Permissions enforced by backend, not hidden in frontend | COMPLETED | `deps.py` | Authz tests | - | `docs/platform-api.md` | PASS (baseline) | - |
| GOV-18 | §12 | No frontend-only permission checks | COMPLETED | Role-aware UI + backend checks | `releases.test.tsx` | - | `docs/ui-plan.md` | PASS (baseline) | - |
| GOV-19 | §12 | Explicit approval for sensitive actions | IN PROGRESS | Confirmation dialogs | `releases.test.tsx` | Enforced confirm | `docs/ui-plan.md` | PENDING | Approval identity recorded |
| GOV-20 | §14 Phase 11 | Local TLS for Nginx with secure headers | COMPLETED | `containers/nginx/nginx.conf`, `containers/nginx/tls/` | `nginx -t`, live curl over HTTPS with the CA | CA-signed, TLS 1.2/1.3, keys mode 600, gitignored | `docs/security.md` | PASS | Dual listener: HTTPS 8443 verified, HTTP 8080 retained |

---

## WS13 - UI/UX and responsive design (§11)

| ID | Spec ref | Requirement | Status | Implementation location | Test evidence | Security verification | Documentation | Acceptance | Notes |
|---|---|---|---|---|---|---|---|---|---|
| UIX-01 | §11 | 20-entry structured sidebar | COMPLETED | `navigation.ts` (20 entries) | `shell.test.tsx`, `portal-smoke.test.tsx` | n/a | `docs/ui-plan.md` | PASS | Self-Service Portal entry added |
| UIX-02 | §11 | Global search | COMPLETED | `Topbar.tsx` | `shell.test.tsx` | n/a | `docs/ui-plan.md` | PASS (baseline) | - |
| UIX-03 | §11 | Breadcrumbs | COMPLETED | `Topbar.tsx` | Smoke tests | n/a | `docs/ui-plan.md` | PASS (baseline) | - |
| UIX-04 | §11 | Notifications | NOT STARTED | - | - | - | missing | PENDING | - |
| UIX-05 | §11 | System health indicator | NOT STARTED | - | - | - | missing | PENDING | CSS exists but no topbar element |
| UIX-06 | §11 | Theme switch | COMPLETED | `ThemeSelector.tsx` | `theme.test.tsx` | n/a | `docs/ui-plan.md` | PASS (baseline) | - |
| UIX-07 | §11 | User profile menu | COMPLETED | `Topbar.tsx` | `app.test.tsx` | n/a | `docs/ui-plan.md` | PASS (baseline) | - |
| UIX-08 | §11 | Loading, error and empty states on each page | COMPLETED | Page components + primitives | Smoke tests, page tests | n/a | `docs/ui-plan.md` | PASS (baseline) | Verify on every new page |
| UIX-09 | §11 | No fake buttons or placeholder actions | IN PROGRESS | Projects placeholder is labelled honestly | Review | n/a | `docs/ui-plan.md` | PENDING | Re-audit all controls at M11 |
| UIX-10 | §11 | Dark palette (true black/charcoal, no navy) | COMPLETED | `tokens.css` | Smoke tests per route | n/a | `docs/ui-plan.md` | PASS (baseline) | - |
| UIX-11 | §11 | Light palette | COMPLETED | `tokens.css` | Smoke tests per route | n/a | `docs/ui-plan.md` | PASS (baseline) | - |
| UIX-12 | §11 | Dark / Light / System modes | COMPLETED | `ThemeProvider.tsx` | `theme.test.tsx` | n/a | `docs/ui-plan.md` | PASS (baseline) | - |
| UIX-13 | §11 | Instant switch, persistence, startup correctness | COMPLETED | `ThemeProvider.tsx` | `theme.test.tsx` | n/a | `docs/ui-plan.md` | PASS (baseline) | - |
| UIX-14 | §11 | Responsive layout | COMPLETED | `layout.css`, `ui.css`, `AppShell.tsx` | `shell.test.tsx`, smoke tests | n/a | `docs/ui-plan.md` | PASS (baseline) | Browser-level visual check still recommended |

---

## WS14 - Documentation and learning references (§16)

| ID | Spec ref | Requirement | Status | Implementation location | Test evidence | Security verification | Documentation | Acceptance | Notes |
|---|---|---|---|---|---|---|---|---|---|
| DOC-01 | §16 | README.md | COMPLETED | `README.md` | Review | No secrets | `README.md` | PASS (baseline) | Keep current |
| DOC-02 | §16 | ROADMAP.md | NOT STARTED | - | - | - | missing | PENDING | Can build on the roadmap doc in this milestone |
| DOC-03 | §16 | PROJECT-STATUS.md | NOT STARTED | - | - | - | missing | PENDING | Generate from this tracker |
| DOC-04 | §16 | ARCHITECTURE.md | IN PROGRESS | `docs/architecture.md` | Review | n/a | `docs/architecture.md` | PENDING | Update for AI, registry, K8s layers |
| DOC-05 | §16 | CHANGELOG.md | NOT STARTED | - | - | - | missing | PENDING | Backfill from Git history |
| DOC-06 | §16 | SECURITY.md | IN PROGRESS | `docs/security.md` | Review | n/a | `docs/security.md` | PENDING | Add AI key management and K8s security |
| DOC-07 | §16 | TEST-REPORT.md | NOT STARTED | - | - | - | missing | PENDING | Generate per milestone |
| DOC-08 | §16 | DEPLOYMENT.md | IN PROGRESS | `docs/containerization.md`, `docs/setup.md` | Review | n/a | Those files | PENDING | Add a single deployment runbook + K8s later |
| DOC-09 | §16 | API-DOCUMENTATION.md | IN PROGRESS | `docs/platform-api.md` + `/docs` | Review | n/a | `docs/platform-api.md` | PENDING | Keep endpoint reference exhaustive |
| DOC-10 | §16 | LEARNING-NOTES.md | IN PROGRESS | `docs/learning/` | Review | n/a | `docs/learning/` | PENDING | Consolidate index |
| DOC-11 | §16 | Per-feature documentation (purpose, config, errors, security, operations) | IN PROGRESS | `docs/*.md` | Review | n/a | Various | PENDING | Template and enforce per milestone |

---

## WS15 - Testing and integration validation (§15)

| ID | Spec ref | Requirement | Status | Implementation location | Test evidence | Security verification | Documentation | Acceptance | Notes |
|---|---|---|---|---|---|---|---|---|---|
| TST-01 | §15 | Backend unit tests | COMPLETED | `apps/platform-api/tests` | 134 passed | n/a | `docs/platform-api.md` | PASS (baseline) | - |
| TST-02 | §15 | API tests | COMPLETED | Same | 134 passed | n/a | `docs/platform-api.md` | PASS (baseline) | - |
| TST-03 | §15 | Integration tests | IN PROGRESS | `test_postgres_integration.py` | 1 skipped (optional) | n/a | `docs/platform-api.md` | PENDING | Run the PostgreSQL test in CI |
| TST-04 | §15 | Authentication tests | COMPLETED | `test_auth.py` | Passed | Lockout covered | `docs/platform-api.md` | PASS (baseline) | - |
| TST-05 | §15 | Authorization tests | COMPLETED | Multiple routers | Passed | RBAC covered | `docs/platform-api.md` | PASS (baseline) | - |
| TST-06 | §15 | Frontend component tests | COMPLETED | `apps/web/src/test` | 99 passed | n/a | `docs/ui-plan.md` | PASS (baseline) | - |
| TST-07 | §15 | Frontend page tests | COMPLETED | Same | 99 passed | n/a | `docs/ui-plan.md` | PASS (baseline) | - |
| TST-08 | §15 | Functional workflow tests | IN PROGRESS | Releases/users flows | Passing subset | Confirmations covered | `docs/ui-plan.md` | PENDING | Add more end-to-end user journeys |
| TST-09 | §15 | Responsive UI tests | IN PROGRESS | jsdom + class assertions | `shell.test.tsx` | n/a | `docs/ui-plan.md` | PENDING | Add a real browser check |
| TST-10 | §15 | Container build tests | IN PROGRESS | Manual builds | Build logs | n/a | `docs/containerization.md` | PENDING | Automate image build checks |
| TST-11 | §15 | Service startup tests | IN PROGRESS | Manual compose start | Runtime check 2026-12-20 | n/a | `docs/containerization.md` | PENDING | Automate smoke start in CI |
| TST-12 | §15 | Health checks | COMPLETED | `/health`, `/ready`, `/healthz`, `/readyz` | Live 200s | n/a | `docs/platform-api.md` | PASS (baseline) | - |
| TST-13 | §15 | Networking tests | IN PROGRESS | Manual port checks | `ss` checks | Loopback-only | `docs/containerization.md` | PENDING | Automated connectivity tests |
| TST-14 | §15 | Volume persistence tests | IN PROGRESS | Documented procedure | Not automated | n/a | `docs/containerization.md` | PENDING | Restart-survival test |
| TST-15 | §15 | Resource-limit tests | NOT STARTED | - | - | - | missing | PENDING | Add compose limits first |
| TST-16 | §15 | CI/CD build tests | COMPLETED | Jenkins 5-stage pipeline | Pipeline runs | Gates active | `docs/jenkins.md` | PASS (baseline) | - |
| TST-17 | §15 | Pipeline failure handling tests | IN PROGRESS | Partial | - | n/a | `docs/jenkins.md` | PENDING | Deliberate failing run documented |
| TST-18 | §15 | Deployment tests | IN PROGRESS | Stub deploy tests | `test_release_actions.py` | Audit covered | `docs/platform-api.md` | PENDING | Sandboxed real deploy |
| TST-19 | §15 | Rollback tests | IN PROGRESS | Stub rollback tests | `test_release_actions.py` | Audit covered | `docs/platform-api.md` | PENDING | Documented real rollback drill |
| TST-20 | §15 | Dependency vulnerability checks | NOT STARTED | - | - | - | missing | PENDING | pip-audit / npm audit gate |
| TST-21 | §15 | Secret detection | COMPLETED | Gitleaks | Clean scans | - | `docs/security.md` | PASS (baseline) | - |
| TST-22 | §15 | Container scanning | COMPLETED | Trivy | Pipeline runs | - | `docs/security.md` | PASS (baseline) | - |
| TST-23 | §15 | Full end-to-end lifecycle test | NOT STARTED | - | - | - | missing | PENDING | Commit -> deploy -> monitor -> release -> rollback |

---

## WS16 - Kubernetes readiness and migration (§4, §14 future phase)

| ID | Spec ref | Requirement | Status | Implementation location | Test evidence | Security verification | Documentation | Acceptance | Notes |
|---|---|---|---|---|---|---|---|---|---|
| K8S-01 | §4 | Kubernetes architecture assessment | NOT STARTED | - | - | - | missing | PENDING | Requires approval to use the host K3s or another cluster |
| K8S-02 | §4 | OCI-compatible container images | IN PROGRESS | `app/Containerfile`, `apps/*/Containerfile` | Built images | Non-root where possible | `docs/containerization.md` | PENDING | Audit against K8s security context |
| K8S-03 | §4 | Kubernetes manifests (Deployments, StatefulSets, Services) | NOT STARTED | `kubernetes/` (empty) | - | - | missing | PENDING | - |
| K8S-04 | §4 | Helm charts or equivalent packaging | NOT STARTED | - | - | - | missing | PENDING | - |
| K8S-05 | §4 | Persistent storage (PVC/StorageClass) | NOT STARTED | - | - | - | missing | PENDING | - |
| K8S-06 | §4 | ConfigMaps and Secrets | NOT STARTED | - | - | - | missing | PENDING | - |
| K8S-07 | §4 | Namespaces and RBAC | NOT STARTED | - | - | - | missing | PENDING | - |
| K8S-08 | §4 | NetworkPolicies | NOT STARTED | - | - | - | missing | PENDING | - |
| K8S-09 | §4 | Health probes | IN PROGRESS | App health endpoints exist | Live 200s | n/a | `docs/platform-api.md` | PENDING | Map to readiness/liveness probes |
| K8S-10 | §4 | Resource requests and limits | NOT STARTED | - | - | - | missing | PENDING | - |
| K8S-11 | §4 | Ingress | NOT STARTED | - | - | - | missing | PENDING | Replaces Nginx container edge |
| K8S-12 | §4 | Monitoring integration | NOT STARTED | - | - | - | missing | PENDING | - |
| K8S-13 | §4 | Logging integration | NOT STARTED | - | - | - | missing | PENDING | - |
| K8S-14 | §4 | Backup and restore on K8s | NOT STARTED | - | - | - | missing | PENDING | - |
| K8S-15 | §4 | Deployment validation | NOT STARTED | - | - | - | missing | PENDING | - |
| K8S-16 | §4 | Rollback testing | NOT STARTED | - | - | - | missing | PENDING | - |

---

## Change log for this tracker

| Date | Change | By |
|---|---|---|
| 2026-12-20 | Baseline created from the compliance report at `cbf6011` | M00 planning |
| 2026-12-20 | M01 slice: AI provider config, encrypted keys, masked API, portal card | M01 |
| 2026-12-20 | M01 complete: Anthropic/Gemini adapters, history endpoint + UI, isolation guard | M01 |
| 2026-12-20 | M02 complete: Projects registry (CRUD, archive/restore, history) | M02 |
| 2026-12-20 | M03: Self-Service Portal, deployment request workflow; 20th nav entry | M03 |
| 2026-12-20 | M04: local OCI registry, manifest promotion, cleanup proposals | M04 |
| 2026-12-20 | M05: release evidence passports, missing-evidence reporting, trace | M05 |
| 2026-12-20 | M06: supply-chain tool status, SBOM/signature integration, findings | M06 |
| 2026-12-20 | M07: Restic runner, status/snapshots, backup/check, bounded admin restore | M07 |
| 2026-12-20 | M08 slice 1: logs time-range selection | M08 |
| 2026-12-20 | M09 slice 1: resource-aware readiness assessment | M09 |
| 2026-12-20 | M10 slice 1: local TLS on Nginx | M10 |
| 2026-12-20 | M10 slice 2: JWT revocation on logout | M10 |
