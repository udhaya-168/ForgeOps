# ForgeOps Implementation Roadmap - 100% Master Specification

Baseline: `main` at `cbf6011`, 2026-12-20. The authoritative baseline gap
analysis is `docs/reports/forgeops-spec-compliance-2026-12-20.md`; every
requirement is tracked in `FORGEOPS-100-PERCENT-TRACKER.md`.

## 1. Principles

1. Preserve the working platform: React + FastAPI + PostgreSQL on rootless Podman.
2. Podman is the development and validation environment; Kubernetes is the final
   orchestration target and is only touched in its designated milestones.
3. No Ollama, local LLM or GPU inference. AI uses external provider APIs.
4. AI recommends; deterministic authorization and explicit approval execute.
5. One milestone at a time, on its own feature branch, with tests and docs before merge.
6. No requirement is marked complete without evidence (see
   `FORGEOPS-FINAL-ACCEPTANCE-PLAN.md`).
7. Optimize for the host: 2 cores / 4 threads, ~16 GiB RAM, ~79 GiB disk. Do not run
   every service at once when a smaller profile is enough.
8. No cloud deployment, no Docker replacement, no K3s changes without approval.

## 2. Milestone overview

| Milestone | Name | Tracker workstreams | Depends on | Size |
|---|---|---|---|---|
| M00 | Existing implementation audit and backlog | All (baseline) | - | S |
| M01 | Mandatory AI provider integration | WS10, CP-06/CP-08 in part | M00 | L |
| M02 | Complete Projects module | MOD-02, CP-08 | M01 (for service patterns) | M |
| M03 | Self-Service Developer Portal | MOD-20, UIX-01 | M02 | M |
| M04 | Local container registry | REG-01..09 | M00 | M |
| M05 | Release Evidence Passport | INT-02, MOD-09, CP-08 | M01, M04 | L |
| M06 | SBOM, Cosign and supply-chain security | SEC-03..05, SEC-08..11, MOD-11 | M05 | L |
| M07 | Restic backup and recovery | BKP-01..10, MOD-16 | M00 | M |
| M08 | Complete existing module gaps | MOD-01/03..08/13..15/17/19, CI, DEP, OBS rows | M01-M07 | L |
| M09 | Advanced Engineering Intelligence | WS11, AI-15..19 | M01, M05, M06, M08 | XL |
| M10 | Security hardening and TLS | GOV-04..13, DEP-16/17, TLS | M08 | M |
| M11 | Complete UI/UX and integration settings | UIX-01..09, MOD-19, CP-07 | M08 | M |
| M12 | Kubernetes architecture and deployment assets | K8S-01..14 | M10 | L |
| M13 | Kubernetes deployment and validation | K8S-15..16 | M12, approval to use a cluster | L |
| M14 | Full end-to-end testing | TST rows, §20 lifecycle | M01-M13 | L |
| M15 | Documentation, final audit and 100% acceptance | WS14, final acceptance | M14 | M |

Sizes are relative effort signals, not time estimates.

## 3. Milestone detail

### M00 - Existing implementation audit and backlog

Scope: read the master specification and the repository, map every requirement,
produce the tracker, roadmap, backlog and acceptance plan.

Deliverables: `FORGEOPS-100-PERCENT-TRACKER.md`,
`FORGEOPS-IMPLEMENTATION-ROADMAP.md`, `FORGEOPS-IMPLEMENTATION-BACKLOG.md`,
`FORGEOPS-FINAL-ACCEPTANCE-PLAN.md`, plus the compliance report already at
`docs/reports/forgeops-spec-compliance-2026-12-20.md`.

Exit criteria: all four documents exist, every master-spec area maps to at least
one requirement ID, and the user approves M01.

### M01 - Mandatory AI provider integration

Scope: the AI foundation, not the intelligence features.

- Provider adapter interface plus OpenAI, Anthropic, Gemini and OpenAI-compatible
  adapters (`apps/platform-api/app/adapters/ai/`).
- Persistence: provider configuration, encrypted API keys, request/usage records.
- Encryption at rest using a key derived from a platform secret; document the
  key-management design. Never return the full key to the browser.
- Settings -> AI Provider Configuration page: provider, endpoint, key (write-only),
  model, connection test, model test, enable/disable, timeout, usage, request and
  error history, rate-limit feedback.
- Admin-only RBAC, audit records, timeouts, graceful degradation when unavailable.
- Tests: adapter mocks, key masking, encryption round-trip, no-key-in-logs canary,
  RBAC, disabled-provider behavior, UI flows.

Exit criteria: a configured provider can complete a request and a model test; the
platform keeps working with AI disabled or unreachable; no secret appears in
responses, logs or the frontend bundle.

### M02 - Complete Projects module

Scope: project entity and CRUD (register, edit, archive), repository/environment
associations, build and deployment configuration references, health and history,
RBAC (admin/developer write, viewer read), audit records, portal page replacing
the placeholder, and preparation for OpsMind AI and CyberSentinel AI registration.

Exit criteria: projects persist in PostgreSQL, survive restart, are covered by
API and UI tests, and are documented.

### M03 - Self-Service Developer Portal

Scope: `/self-service` page and navigation entry (20th module), showing the
caller's projects, repository access, build trigger, pipeline status, deployment
requests, environments, release history, documentation links and project health,
with RBAC and approval-aware actions.

Exit criteria: the sidebar has all 20 modules; self-service actions are
authorized, audited and tested; viewers see read-only views.

### M04 - Local container registry

Scope: a lightweight OCI registry running in Podman, push/pull through the
platform, tag and metadata management, vulnerability metadata linkage, cleanup
proposals (never automatic deletion), promotion between environments.

Exit criteria: an image can be pushed, listed, pulled and promoted; deletion
requires explicit approval; registry survives restart with a persistent volume.

### M05 - Release Evidence Passport

Scope: a persisted release record linking commit -> build -> tests -> security
scan -> SBOM -> image -> signature -> approval -> deployment -> health
verification, with a portal view and API. Missing evidence must be shown as
missing, never inferred.

Exit criteria: at least one release is traceable end to end with stored evidence
and an API/UI view; a release with missing evidence is visibly incomplete.

### M06 - SBOM, Cosign and supply-chain security

Scope: Syft SBOM generation stored with builds/releases, Cosign signing and
verification, Security Center views for SBOM and signatures, policy evaluation,
findings history, risk classification and remediation tracking. SonarQube is
assessed last and is optional.

Exit criteria: SBOM and signature evidence appear for a real image; verification
fails correctly for an unsigned or tampered image; tests cover both paths.

### M07 - Restic backup and recovery

Scope: Restic repository initialization, backup of PostgreSQL dump, Gitea data,
Jenkins home, platform configuration and deployment metadata; retention;
restore plan/execute from the portal with RBAC and confirmation; recovery
verification into an isolated target; documentation and a dated restore drill.

Exit criteria: a backup is created, listed and restored; the restored data is
verified; the legacy script remains available until the user approves removal.

### M08 - Complete existing module gaps

Scope: close the PENDING rows for the already-live modules:

- Dashboard: pending approvals, security findings, release status, utilization,
  recent activity, filtering.
- Source Control: branches, commits, pull requests, webhook management, status.
- Pipelines/Builds: trigger, stages, logs, test results, retry, history,
  artifacts and traceability.
- Containers: controlled start/stop/restart/inspect/logs, volumes, networks.
- Registry: see M04.
- Deployment/Rollback: environment and image selection, approvals, config
  comparison, adapter abstraction, rollback eligibility and evidence.
- Monitoring: charts and historical queries; container metrics if feasible.
- Logs: time range, filters, access control, redaction.
- Alerts: acknowledgement and resolution tracking, routing configuration.
- Users: six-role model and session management.
- Projects: see M02; Self-Service: see M03; Settings: see M11.

Exit criteria: every MOD row not owned by another milestone reaches COMPLETED.

### M09 - Advanced Engineering Intelligence

Scope: the twelve §10 capabilities plus the AI explanation features that depend
on them:

Change Impact, Release Intelligence, Deployment Safety Guardian, What-If,
Digital Twin, Drift Detection, Failure Replay, Engineering Memory, Resource-Aware
DevOps, Engineering Sandbox, SafeOps umbrella, and AI assistance for pipeline,
infrastructure and security explanations.

Deterministic evidence first; AI explains and recommends but never executes.
The sandbox is isolated from live services and never injects failures into the
host without authorization.

Exit criteria: each capability has a real implementation, tests, documentation
and evidence appropriate to its maturity; none is labeled more mature than it is.

### M10 - Security hardening and TLS

Scope: session revocation and expiry UX, general rate limiting, encrypted
integration configuration, least-privilege review, local TLS for Nginx with
secure headers, database-migration compatibility planning for rollback, approval
identity recording.

Exit criteria: TLS verified locally, security checklist reviewed, Gitleaks clean,
and authorization tests pass for every new endpoint.

### M11 - Complete UI/UX and integration settings

Scope: notifications control, system-health indicator, settings pages for every
integration with states (not configured / configured / connected / failed /
disabled), accessibility and responsive review, removal of any non-functional
control, and a final page-by-page audit.

Exit criteria: every nav entry renders a functional page; no fake controls; both
themes verified across all routes.

### M12 - Kubernetes architecture and deployment assets

Scope: assessment, OCI image audit, manifests (Deployments, StatefulSets,
Services, Ingress, ConfigMaps, Secrets, PVCs, StorageClass), namespaces, RBAC,
NetworkPolicies, probes, resource requests/limits, Helm chart, monitoring and
logging integration, backup/restore design, documentation.

This milestone produces and validates assets statically (`kubectl --dry-run`,
`helm template`, schema checks). It does not deploy.

Exit criteria: `kubectl`/Helm validation passes for every manifest, and the user
approves the cluster target for M13.

### M13 - Kubernetes deployment and validation

Scope: deploy to an approved cluster, verify pods, probes, services, ingress,
persistent data, monitoring, logging, backup/restore, rollback.

Blocked until the user explicitly approves using the host K3s or another cluster.
The host K3s service is currently active/enabled and must not be modified without
approval.

Exit criteria: the platform runs on Kubernetes, all modules reachable, and a
rollback drill succeeds.

### M14 - Full end-to-end testing

Scope: the §20 lifecycle from commit through pipeline, build, tests, security
scan, image, registry, deployment, health, monitoring, logging, release record
and rollback validation; plus resource-limit, volume-persistence and failure
handling tests.

Exit criteria: an automated or scripted E2E run passes and its output is stored
as evidence.

### M15 - Documentation, final audit and 100% acceptance

Scope: the complete required document set (ROADMAP, PROJECT-STATUS,
ARCHITECTURE, CHANGELOG, SECURITY, TEST-REPORT, DEPLOYMENT, API-DOCUMENTATION,
LEARNING-NOTES), tracker closeout, and a final audit against the master
specification.

Exit criteria: no mandatory requirement remains open; the acceptance checklist in
`FORGEOPS-FINAL-ACCEPTANCE-PLAN.md` is signed off with evidence links.

## 4. Sequence rationale

- AI comes first because many later features (Release Intelligence, What-If,
  Memory) consume it, and the encrypted-key foundation must exist before more
  secrets are added.
- Projects and Self-Service come next because they unlock the remaining module
  count and give releases something real to reference.
- Registry, Release Evidence Passport and supply chain form a chain: images must
  exist before they can be signed or attached to releases.
- Backup (Restic) is independent and can be parallelized in a separate session.
- Module gap closure follows the foundation work so pages are upgraded once, not
  twice.
- Advanced intelligence comes after the evidence sources it reads are real.
- Security/TLS and UI polish precede Kubernetes packaging.
- Kubernetes assets precede the deployment, which precedes final E2E and audit.

## 5. Parallelizable tracks

On a 2-core host, at most two tracks at once, and only when they do not share files:

- Track A (backend/data): M01 -> M02 -> M05 -> M06
- Track B (portal/UI): M03 -> M11 (after M02)
- Track C (ops): M04, M07, M10
- Track D (K8s): M12 (design only) while M08/M09 run

## 6. Resource strategy

- Stop Jenkins/Gitea/Grafana/Loki when not testing them; keep Postgres, API,
  Platform API and Nginx for development.
- Use SQLite-backed tests; reserve PostgreSQL for integration checks.
- No additional heavyweight services (SonarQube) unless measured to fit.
- Measure before/after each component: `free -h`, `uptime`,
  `podman stats --no-stream`, `ss -tulpen`.

## 7. Risk register

| Risk | Impact | Mitigation |
|---|---|---|
| Scope is very large (235 requirements) | Long campaign, drift | Tracker-driven milestones, one at a time |
| AI provider keys are real secrets | Leakage | Encrypted storage, masking, canary tests, Gitleaks |
| K3s currently running on host | Unsanctioned change | Explicit approval gate before M13 |
| 2-core host overload during full stack | Slow/flaky tests | Lightweight profiles, stop unused services |
| Real deploy/rollback mutates live state | Outage | Sandboxed/stub first, explicit approval for live drills |
| Restic migration touches existing backups | Data loss | Keep old backups, restore drill, no deletion without approval |
| Container-name races on `up` | Startup errors | Use `--force-recreate` per stack file or start services individually |

## 8. Approval gates

Explicit user approval is required before:

1. Starting M01 implementation (the first milestone).
2. Any change to system configuration, services, firewall or networking.
3. Using the host K3s for M13.
4. Deleting images, volumes, containers or the legacy backup scripts.
5. Real deploy/rollback runs against live services.
6. Merging each milestone to `main`.

## 9. Proposed first milestone for approval

**M01 - Mandatory AI provider integration.**

Why first: it is mandatory in the specification, currently 0% implemented, and
everything else in "intelligence" depends on it. It also establishes the
encrypted-secret pattern needed by later integrations.

Suggested first slice for M01 (small and verifiable):

1. Persistence + encryption for provider configuration and keys.
2. Provider adapter interface with one adapter (OpenAI-compatible) and mocked
   tests.
3. `GET/PUT /api/v1/settings/ai` (admin-only, key masked) and
   `POST /api/v1/settings/ai/test`.
4. Settings -> AI Provider page with masked key, enable/disable and connection
   test.
5. Documentation + tracker update.

Awaiting approval before writing code.
