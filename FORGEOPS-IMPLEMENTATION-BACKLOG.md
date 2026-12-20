# ForgeOps Implementation Backlog

Baseline: `main` at `cbf6011`. Each task maps to requirement IDs in
`FORGEOPS-100-PERCENT-TRACKER.md` and to a milestone in
`FORGEOPS-IMPLEMENTATION-ROADMAP.md`.

Rows marked COMPLETED at baseline need no implementation. They are guarded by
the regression suite that must pass on every milestone:

```bash
cd apps/platform-api && .venv/bin/pytest
cd apps/web && npm test -- --reporter=dot && npm run build
```

Definition of done for every task below: implementation + backend/frontend
integration + tests + security review + documentation + tracker update.

---

## M01 - Mandatory AI provider integration

| Task | Tracker IDs | Work | Acceptance test |
|---|---|---|---|
| M01-T1 | AI-01 | Provider adapter interface (`adapters/ai/base.py`) and an OpenAI-compatible adapter | Mocked HTTP: request shape, response parsing, typed errors for timeout/401/429/5xx |
| M01-T2 | AI-01 | Anthropic and Gemini adapters behind the same interface | Mocked per-provider request/response tests |
| M01-T3 | AI-05, AI-06, AI-07, AI-08 | Encrypted key storage, masked reads, admin-only access, no key in logs | Encryption round-trip; canary key never appears in API response, logs, or frontend bundle; 403 for non-admin |
| M01-T4 | AI-02, AI-03, AI-04, AI-11 | `GET/PUT /api/v1/settings/ai`, provider/endpoint/model fields, key replacement, enable/disable, timeout | API tests for validation, defaults, replacement, disabled state; UI test for masked form |
| M01-T5 | AI-09, AI-10 | Connection test and model test endpoints | Success, invalid key, unreachable endpoint, and timeout paths (mocked) |
| M01-T6 | AI-12, AI-13, AI-14 | Usage/token records, request and error history, rate-limit handling | Usage rows persisted; 429 surfaces a clear message with backoff |
| M01-T7 | AI-20 | AI isolation: platform works when AI is disabled/unavailable; AI cannot execute actions | Integration test with provider down; architecture test ensures AI has no action-runner dependency |
| M01-T8 | CP-08 | AI configuration and usage tables with migrations | Migration applies on PostgreSQL and SQLite; data survives restart |

Exit: M01 acceptance tests green, docs updated (`docs/platform-api.md`,
`docs/security.md` key management), tracker rows updated.

---

## M02 - Complete Projects module

| Task | Tracker IDs | Work | Acceptance test |
|---|---|---|---|
| M02-T1 | CP-01, MOD-02 | Project service layer, model, migration, repositories | Service unit tests; no router-only business logic |
| M02-T2 | MOD-02 | CRUD API: register, edit, archive; unique identity; environments and repo association | API tests: create/read/update/archive, duplicate name 409, RBAC 401/403/200 |
| M02-T3 | MOD-02 | Build/deployment configuration references, project health and history | API tests for config round-trip and history ordering |
| M02-T4 | MOD-02 | Projects page replacing the placeholder; admin/developer write, viewer read | UI tests: list, create, edit, archive, error/empty states |
| M02-T5 | MOD-02 | Audit records for project changes; future-project registration readiness | Audit test for create/update/archive; fields accept OpsMind/CyberSentinel style identities |

Exit: project data persists in PostgreSQL, survives restart, documented in
`docs/platform-api.md` and `docs/ui-plan.md`.

---

## M03 - Self-Service Developer Portal

| Task | Tracker IDs | Work | Acceptance test |
|---|---|---|---|
| M03-T1 | MOD-20, UIX-01 | `/self-service` route and 20th navigation entry | `shell.test.tsx`: 20 nav links; route renders |
| M03-T2 | MOD-20 | Caller-scoped view: projects, repository access, environments, release history, project health | API test: a developer sees only permitted projects |
| M03-T3 | MOD-20 | Build trigger and deployment request actions with RBAC + approvals | UI/API tests: viewer cannot trigger; developer can request; action audited |
| M03-T4 | MOD-20 | Documentation and pipeline status panel | UI test renders docs links and status |

---

## M04 - Local container registry

| Task | Tracker IDs | Work | Acceptance test |
|---|---|---|---|
| M04-T1 | REG-01 | Lightweight OCI registry service in Podman with a persistent volume | Push/pull via curl or podman succeeds; data survives restart |
| M04-T2 | REG-02 | Platform API push/pull helpers or documented client workflow | Integration test against the running registry |
| M04-T3 | REG-03, REG-04, REG-05, REG-06 | Registry page: repositories, tags, metadata, history, sizes | UI/API tests with a mocked registry catalog |
| M04-T4 | REG-07 | Vulnerability metadata linkage from Trivy reports | Report present/absent paths |
| M04-T5 | REG-08, REG-10 | Cleanup proposals with retention checks; never automatic | Test: proposal lists only candidates; deletion requires explicit approval |
| M04-T6 | REG-09 | Image promotion between environments | Test: promoted tag recorded with audit |
| M04-T7 | REG-11, REG-12, REG-13 | Controlled container lifecycle, inspect/logs, volumes/networks in the portal | RBAC + audit tests; no arbitrary shell |

---

## M05 - Release Evidence Passport

| Task | Tracker IDs | Work | Acceptance test |
|---|---|---|---|
| M05-T1 | INT-02 | Evidence model and migration: commit, build, tests, scan, SBOM, image, signature, approval, deployment, health | Schema and repository tests |
| M05-T2 | INT-02 | API to create/read a passport and attach evidence | API tests: complete and incomplete passports |
| M05-T3 | MOD-09 | Release Management page shows the passport with missing evidence marked missing | UI test for complete vs incomplete release |
| M05-T4 | INT-02 | Traceability query: vulnerable dependency -> builds/images/releases/deployments | Query test with seeded records |

---

## M06 - SBOM, Cosign and supply-chain security

| Task | Tracker IDs | Work | Acceptance test |
|---|---|---|---|
| M06-T1 | SEC-03 | Syft SBOM generation and storage for build images | SBOM artifact exists for a real image and is listed |
| M06-T2 | SEC-04 | Cosign signing with a documented key strategy | Sign a real image; verification succeeds |
| M06-T3 | SEC-05 | Signature verification (and tamper/unsigned failure path) | Tests: signed passes, unsigned fails, tampered digest fails |
| M06-T4 | SEC-08 | Policy evaluation over Gitleaks/Trivy/SBOM/signature evidence | Policy engine unit tests; gate status reflects evidence |
| M06-T5 | SEC-09, SEC-10, SEC-11 | Findings history, risk classification, remediation tracking | Persistence + UI tests |
| M06-T6 | MOD-11, SEC-06 | Security Center shows SBOM and signature evidence; SonarQube optional assessment | UI tests; assessment documented |

---

## M07 - Restic backup and recovery

| Task | Tracker IDs | Work | Acceptance test |
|---|---|---|---|
| M07-T1 | BKP-01 | Restic repository initialization and configuration | Init + snapshot listing works |
| M07-T2 | BKP-02, BKP-08 | Backup script: PG dump, Gitea, Jenkins, platform DB/config, release log | Snapshot contains every required path |
| M07-T3 | BKP-05 | Restore planning (dry run, target selection, confirmation) | Plan output lists files and target; no changes in dry run |
| M07-T4 | BKP-06 | Restore execution from the portal with RBAC + explicit confirmation | 403 for viewer; audit record; isolated target restored |
| M07-T5 | BKP-07, BKP-10 | Recovery verification into an isolated target and a dated restore drill | Restored data checksum/content verified; drill recorded in docs |
| M07-T6 | MOD-16 | Backup page shows Restic snapshots, status, retention, restore state | UI tests |
| M07-T7 | BKP-09 | Retention never deletes without approval; legacy script retained | Review + test of retention boundaries |

---

## M08 - Complete existing module gaps

| Task | Tracker IDs | Work | Acceptance test |
|---|---|---|---|
| M08-T1 | MOD-01 | Dashboard completion (approvals, findings, release, utilization, activity, filters) | UI test per card; summary API fields |
| M08-T2 | MOD-03, SCM-02, SCM-03, SCM-04, SCM-05, SCM-06, SCM-07, SCM-08 | Source Control depth: branches, commits, PRs, webhooks, registration, status, config | Adapter tests + UI tests; RBAC on webhook changes |
| M08-T3 | MOD-04, CI-02, CI-03, CI-04, CI-05, CI-06, CI-07, CI-08, CI-09 | Pipelines: create, trigger, stages, logs, tests, history, failure info, retry | API/UI tests; secrets redacted in logs; audit on trigger |
| M08-T4 | MOD-05, CI-12, CI-13, CI-14 | Builds: metadata, artifacts, duration, dependency info, reproducibility, commit traceability | API/UI tests with a mocked Jenkins build |
| M08-T5 | MOD-06 | Container lifecycle controls, inspect, logs, volumes, networks | RBAC + audit; no arbitrary command input |
| M08-T6 | MOD-07, MOD-08, DEP-01, DEP-02, DEP-03, DEP-05, DEP-08, DEP-09, DEP-10, DEP-11, DEP-12, DEP-15 | Deployment/Rollback depth: environments, image selection, status, config comparison, approvals, adapter interface, eligibility, evidence | Adapter unit tests; UI tests; DB migration caution test for DEP-16 in M10 |
| M08-T7 | MOD-10 | Rollback page completion with evidence view | UI test |
| M08-T8 | MOD-13, OBS-04, OBS-05 | Monitoring: charts, historical range queries, container metrics assessment | API range test; UI chart smoke |
| M08-T9 | MOD-14, OBS-08, OBS-09, OBS-10 | Logs: time range, filters, role-based access, redaction | Access matrix tests; redaction test |
| M08-T10 | MOD-15, OBS-12, OBS-13, OBS-15, OBS-16 | Alerts: acknowledgement, resolution tracking, routing config, dashboards, failure detection | API/UI tests; resolution requires verification |
| M08-T11 | MOD-17, GOV-16 | Six-role model with migration and session management | Role matrix tests; old-role migration test |
| M08-T12 | CP-06 | Background task execution for long-running integration jobs | Job runs off-request and reports status |

---

## M09 - Advanced Engineering Intelligence

| Task | Tracker IDs | Work | Acceptance test |
|---|---|---|---|
| M09-T1 | INT-01, AI-16 | Change Impact: deterministic dependency analysis, then AI explanation | Fixture repo change maps to affected services/tests; AI explanation is evidence-bound |
| M09-T2 | INT-03 | Release Intelligence from actual evidence | Readiness result for ready/not-ready releases; rationale lists evidence |
| M09-T3 | INT-04, INT-05 | Deployment Safety Guardian and What-If | Blocker/warning cases (low disk, unhealthy DB, port conflict); verified vs possible risks separated |
| M09-T4 | INT-06, INT-07 | Infrastructure Digital Twin and Drift Detection | Topology built from live inventory; drift shows differences and never auto-fixes |
| M09-T5 | INT-08 | Failure Replay Laboratory | Captures sanitized evidence from a failed build/deploy; no secrets |
| M09-T6 | INT-09 | Engineering Memory | Stores incidents/resolutions; search returns confirmed vs suggested labels |
| M09-T7 | INT-10 | Resource-Aware DevOps | Scheduler refuses/queues work when CPU/RAM/disk thresholds are exceeded |
| M09-T8 | INT-11 | Engineering Sandbox | Isolated environment; failure injection only inside the sandbox; host untouched |
| M09-T9 | INT-12 | SafeOps umbrella: evidence -> recommendation -> approval -> execution -> verification -> lesson | End-to-end test with a fake risky change requiring approval |
| M09-T10 | AI-15, AI-17, AI-18, AI-19 | AI explanations for pipeline, release, deployment safety, infrastructure, security reports, knowledge assistant | Mocked provider tests; AI disabled still shows deterministic results |

---

## M10 - Security hardening and TLS

| Task | Tracker IDs | Work | Acceptance test |
|---|---|---|---|
| M10-T1 | GOV-04 | Session revocation/expiry UX and session list | Expired/revoked token rejected; UI redirects |
| M10-T2 | GOV-08, GOV-09, GOV-12 | Secret management review and encrypted integration configuration | Encryption tests; no plaintext secrets in DB |
| M10-T3 | GOV-11 | General API rate limiting | 429 after the configured burst; headers present |
| M10-T4 | GOV-13, GOV-19 | Container security review and recorded approver identity | Review checklist; approval records actor |
| M10-T5 | GOV-20 | Local TLS for Nginx with secure headers | `curl --cacert` succeeds; HTTP redirects; `nginx -t` passes |
| M10-T6 | DEP-16, DEP-17 | Database migration compatibility planning and rollback approval | Documented compatibility matrix; rollback blocked when incompatible |
| M10-T7 | CP-05, CP-07 | Structured logging and typed domain errors | Log format test; error envelope test |

---

## M11 - Complete UI/UX and integration settings

| Task | Tracker IDs | Work | Acceptance test |
|---|---|---|---|
| M11-T1 | UIX-04 | Notifications control | UI test |
| M11-T2 | UIX-05 | System health indicator in the topbar | UI test with mocked health |
| M11-T3 | MOD-19 | Per-integration settings pages with five states (not configured, configured, connected, failed, disabled) | UI/API tests per state; configured never implies connected |
| M11-T4 | MOD-19 | Kubernetes settings section (cluster config placeholder until M12) | UI test |
| M11-T5 | UIX-09 | Full control audit: no fake buttons; every control has an action or is removed | Manual audit checklist + code search |
| M11-T6 | UIX-01, UIX-02, UIX-03, UIX-04, UIX-05, UIX-06, UIX-07, UIX-08, UIX-09, UIX-10, UIX-11, UIX-12, UIX-13, UIX-14 | Final accessibility/responsive/theme pass across all 20 pages | Smoke suite in both themes, zero console errors |

---

## M12 - Kubernetes architecture and deployment assets

| Task | Tracker IDs | Work | Acceptance test |
|---|---|---|---|
| M12-T1 | K8S-01, K8S-02 | Architecture assessment and OCI image audit | Documented assessment; images run as non-root with read-only root where possible |
| M12-T2 | K8S-03 | Deployments, StatefulSets, Services for API, platform API, web, Postgres, Gitea, Jenkins, monitoring | `kubectl apply --dry-run=server` (or client) passes for all manifests |
| M12-T3 | K8S-04 | Helm chart with values per environment | `helm lint` and `helm template` pass |
| M12-T4 | K8S-05, K8S-06 | PVCs/StorageClass, ConfigMaps, Secrets | Rendered manifests validated; secrets never committed |
| M12-T5 | K8S-07, K8S-08 | Namespaces, RBAC, NetworkPolicies | RBAC review; NetworkPolicy allows required flows only |
| M12-T6 | K8S-09, K8S-10, K8S-11 | Probes, resources, Ingress | Manifest validation; probe paths match live endpoints |
| M12-T7 | K8S-12, K8S-13, K8S-14 | Monitoring, logging, backup/restore design for K8s | Design docs with manifests |
| M12-T8 | K8S-09, K8S-10, K8S-11, K8S-12, K8S-13, K8S-14 | Validation report | `helm template` + kubeconform/`kubectl --dry-run` evidence |

---

## M13 - Kubernetes deployment and validation

Blocked until the user explicitly approves the cluster target (host K3s is
running and must not be changed without approval).

| Task | Tracker IDs | Work | Acceptance test |
|---|---|---|---|
| M13-T1 | K8S-15 | Deploy to the approved cluster | All pods Running/Ready; services reachable |
| M13-T2 | K8S-15 | Persistent storage and data survival | Restart a pod; data persists |
| M13-T3 | K8S-15 | Monitoring/logging integration | Prometheus targets up; logs queryable |
| M13-T4 | K8S-15 | Backup/restore on K8s | Snapshot + restore verified |
| M13-T5 | K8S-16 | Rollback drill | Failed release rolls back; health verified |
| M13-T6 | K8S-15, K8S-16 | Validation report | Evidence file with commands and outputs |

---

## M14 - Full end-to-end testing

| Task | Tracker IDs | Work | Acceptance test |
|---|---|---|---|
| M14-T1 | TST-03 | Run the PostgreSQL integration test | Passes in CI against real PostgreSQL |
| M14-T2 | TST-08 | Functional workflow suite expansion | Key user journeys pass |
| M14-T3 | TST-09 | Browser-level responsive check | Playwright or documented manual matrix with evidence |
| M14-T4 | TST-10, TST-11 | Automated image build and service startup checks | CI job output |
| M14-T5 | TST-13, TST-14, TST-15 | Networking, volume persistence and resource-limit tests | Scripted checks pass |
| M14-T6 | TST-17, TST-18, TST-19 | Pipeline failure, deployment and rollback drills | Deliberate failure and recovery evidence |
| M14-T7 | TST-20 | Dependency vulnerability gate (`pip-audit`, `npm audit`) | Gate runs in CI |
| M14-T8 | TST-23 | Full §20 lifecycle test | Scripted run: commit -> ... -> rollback, output archived |

---

## M15 - Documentation, final audit and 100% acceptance

| Task | Tracker IDs | Work | Acceptance test |
|---|---|---|---|
| M15-T1 | DOC-02, DOC-03 | ROADMAP.md and PROJECT-STATUS.md | Files exist and match the tracker |
| M15-T2 | DOC-04, DOC-06 | ARCHITECTURE.md and SECURITY.md refresh (AI, registry, K8s, key management) | Review checklist |
| M15-T3 | DOC-05 | CHANGELOG.md backfilled from Git history | Covers all merged milestones |
| M15-T4 | DOC-07 | TEST-REPORT.md per milestone | Evidence links for every suite |
| M15-T5 | DOC-08, DOC-09 | DEPLOYMENT.md and API-DOCUMENTATION.md consolidation | Every endpoint and deployment path documented |
| M15-T6 | DOC-10, DOC-11 | LEARNING-NOTES index and per-feature docs template | All features documented |
| M15-T7 | All | Final audit against the master spec and `FORGEOPS-FINAL-ACCEPTANCE-PLAN.md` | No mandatory requirement open; sign-off recorded |

---

## Ready now

The first executable slice is **M01-T1 to M01-T5** (AI foundation). It is
small, testable, and unblocks the rest of the AI and intelligence work.

Awaiting approval to begin.
