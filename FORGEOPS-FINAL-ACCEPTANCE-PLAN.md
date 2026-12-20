# ForgeOps Final Acceptance Plan

Purpose: define exactly how ForgeOps Project 1 will be judged 100% complete
against the Master Specification, so that no requirement is declared done on
the coding agent's word alone.

Related documents:
- `FORGEOPS-100-PERCENT-TRACKER.md` - every requirement and its status
- `FORGEOPS-IMPLEMENTATION-ROADMAP.md` - milestone sequence
- `FORGEOPS-IMPLEMENTATION-BACKLOG.md` - task and test mapping
- `docs/reports/forgeops-spec-compliance-2026-12-20.md` - baseline audit

## 1. The ten validation conditions

Every requirement must pass all ten before it may be marked COMPLETED.

| # | Condition | Required evidence |
|---|---|---|
| 1 | Functionality implemented | Code merged on a feature branch with a commit reference |
| 2 | Backend and frontend integrated | API test plus a UI test or page that consumes it (or a documented reason why no UI applies) |
| 3 | Actual integration tested | Test against the real service or a faithful stub; mocked-only evidence must be labeled mocked |
| 4 | Security verified | RBAC/authz test, input validation, no secret exposure; Gitleaks clean |
| 5 | Error handling verified | Tests for failure, timeout, and invalid-input paths |
| 6 | Persistent data validated where applicable | Restart/round-trip test proving data survives or is intentionally ephemeral |
| 7 | Automated tests passed | Named test file and last run result |
| 8 | Documentation completed | Section in the relevant `docs/*.md` with purpose, config, commands, errors, security, operations |
| 9 | Evidence recorded | Evidence path or log stored in the repository (see section 3) |
| 10 | Final acceptance criteria satisfied | Acceptance result PASS in the tracker, reviewed in M15 |

## 2. Status gates

A requirement moves through the statuses only when the evidence for the next
status exists:

```text
NOT STARTED -> PLANNED -> IN PROGRESS -> IMPLEMENTED -> TESTING -> VERIFIED
            -> DOCUMENTED -> COMPLETED
BLOCKED may replace any status with a documented reason.
```

- IMPLEMENTED: code exists, no passing tests yet.
- TESTING: tests written and running.
- VERIFIED: tests pass in the actual environment.
- DOCUMENTED: the docs section exists.
- COMPLETED: all ten conditions hold and the tracker says PASS.

The final audit (M15) re-checks a random sample of COMPLETED rows plus every
mandatory row, so self-declaration is never sufficient.

## 3. Evidence standard

- Test output: saved log with the command and summary line
  (`... passed`, `134 passed, 1 skipped`).
- Runtime checks: the exact command and its output (for example
  `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8080/health` -> `200`).
- Integration state: response body or report file, secrets redacted.
- Security: Gitleaks/Trivy report path and result; RBAC test name.
- UI: test name, plus a screenshot or browser check where visual behavior
  matters.
- Persistence: before/restart/after comparison.

Evidence is referenced by path or test name in the tracker. Claims without
evidence are treated as IMPLEMENTED at most.

## 4. Workstream acceptance checklists

### WS01 Core platform

- [ ] Every module follows the layered structure (CP-01) with a documented review.
- [ ] Structured logging emits request IDs and never secrets (CP-05).
- [ ] Background jobs have a documented execution model (CP-06).
- [ ] Domain errors are typed and sanitized (CP-07).
- [ ] Persistence covers the entities listed in the specification (CP-08).

### WS02 Twenty modules

- [ ] All 20 nav entries exist and render a functional page (MOD-01..20).
- [ ] Every page has loading, error, and empty states.
- [ ] No page is a placeholder (`ModulePage` is not used by any nav route).
- [ ] Every module has API tests and UI tests.

### WS03 Source management

- [ ] Repo listing, registration, branches, commits, PRs, webhooks, status, config (SCM-01..08).
- [ ] Git/Gitea are integrated, never replaced (SCM-09).

### WS04 CI/CD and builds

- [ ] Pipeline create/trigger/stages/logs/tests/history/failure/retry (CI-02..09).
- [ ] Build metadata, artifacts, dependency info, reproducibility, traceability (CI-12..14).
- [ ] Jenkins credentials never reach the frontend (CI-11 regression).

### WS05 Podman and registry

- [ ] Local registry runs with persistent storage (REG-01).
- [ ] Push/pull/promotion work; cleanup is proposal-only (REG-02, REG-07..10).
- [ ] Container lifecycle actions are controlled and audited (REG-11..14).

### WS06 Deployment and rollback

- [ ] Environment/image selection, approvals, config comparison (DEP-01..09).
- [ ] Deployment adapter interface with a Kubernetes-ready boundary (DEP-10).
- [ ] Rollback eligibility, evidence, DB compatibility, recorded approval (DEP-11..17).

### WS07 DevSecOps and supply chain

- [ ] Trivy, Gitleaks, Syft SBOM, Cosign sign + verify (SEC-01..05).
- [ ] Policy evaluation, findings history, risk, remediation (SEC-08..11).
- [ ] No fabricated scan results (SEC-12 regression).

### WS08 Monitoring, logging, alerting

- [ ] Metrics including container metrics (OBS-01..05).
- [ ] Logs with time range, access control and redaction (OBS-06..10).
- [ ] Alerts with acknowledgement and verified resolution (OBS-11..16).

### WS09 Backup and disaster recovery

- [ ] Restic repository with automation and retention (BKP-01..04).
- [ ] Portal-driven restore with approval (BKP-05..06).
- [ ] A dated restore drill proves recovery (BKP-07, BKP-10).
- [ ] No backup deleted without explicit approval (BKP-09).

### WS10 AI integration

- [ ] Four provider adapter types behind one interface (AI-01).
- [ ] Config page with masked key, enable/disable, timeout (AI-02..04, AI-11).
- [ ] Key encrypted at rest; never returned; never logged; admin-only (AI-05..08).
- [ ] Connection and model tests (AI-09..10).
- [ ] Usage, history, rate limits (AI-12..14).
- [ ] All seven AI feature groups (AI-15..19).
- [ ] AI cannot execute sensitive actions; platform works without AI (AI-20).

### WS11 Advanced intelligence

- [ ] All twelve capabilities (INT-01..12) have real implementations, tests, and docs.
- [ ] Maturity labels match evidence (no "production-ready" without proof).

### WS12 Security and governance

- [ ] Session security, encrypted config, rate limiting, secure credentials (GOV-04..13).
- [ ] Six-role model (GOV-16) with backend enforcement (GOV-17..18).
- [ ] Approval identity recorded (GOV-19).
- [ ] Local TLS verified (GOV-20).

### WS13 UI/UX

- [ ] 20 sidebar entries; topbar with search, breadcrumbs, notifications, health, theme, profile (UIX-01..07).
- [ ] Both themes across every page; persistence (UIX-10..13).
- [ ] Responsive; no fake controls (UIX-09, UIX-14).

### WS14 Documentation

- [ ] README, ROADMAP, PROJECT-STATUS, ARCHITECTURE, CHANGELOG, SECURITY, TEST-REPORT, DEPLOYMENT, API-DOCUMENTATION, LEARNING-NOTES all exist (DOC-01..10).
- [ ] Every feature documents purpose, config, commands, errors, security, operations (DOC-11).

### WS15 Testing

- [ ] Backend unit/API/auth/integration, frontend component/page/workflow/responsive, infrastructure, CI/CD, security suites (TST-01..22).
- [ ] Full end-to-end lifecycle test (TST-23).

### WS16 Kubernetes

- [ ] Assessment, manifests, Helm, storage, secrets, RBAC, NetworkPolicies (K8S-01..14).
- [ ] Deployed and validated on an approved cluster with rollback drill (K8S-15..16).

## 5. Final audit procedure (M15)

1. Freeze `main` for the audit; record the commit hash.
2. Run the full verification set and archive the output:
   - `apps/platform-api/.venv/bin/pytest`
   - `apps/web/npm test -- --reporter=dot` and `npm run build`
   - `podman-compose config` for every compose file
   - `podman run --rm -v nginx.conf:... nginx -t`
   - `./scripts/security-scan.sh secrets`
   - Kubernetes validation (`kubectl --dry-run`, `helm lint`, `helm template`)
   - The end-to-end lifecycle script
3. Re-check every tracker row marked COMPLETED against its evidence link.
4. Re-check every row against the master specification section that produced it.
5. Record any FAIL as a reopened row with status IN PROGRESS.
6. Only when zero mandatory rows are open, sign the acceptance table below.

## 6. Master specification final acceptance mapping (§20)

| §20 criterion | Tracker coverage | Status |
|---|---|---|
| All planned core modules working | MOD-01..20 | Open |
| Frontend and backend integrated | CP-01, every MOD row | Open |
| Persistent storage works | CP-08, M02/M05 migrations | Open |
| Authentication and RBAC work | GOV-01..04, GOV-16..19 | Partial |
| Audit logging works | GOV-10 | Baseline pass |
| Configuration is manageable | MOD-19, CP-03 | Open |
| Integrations have verified states | MOD-19, CP-07 | Open |
| Full DevOps lifecycle demonstrated | TST-23, INT-02 | Open |
| Podman validation | Running stack plus persistence, resources, backup/restore | Partial |
| AI validation (config, secrets, usage, degradation, approvals) | AI-01..20 | Open |
| Advanced intelligence with evidence | INT-01..12 | Open |
| Kubernetes readiness and validated deployment | K8S-01..16 | Open |
| Future ecosystem readiness | MOD-02 registration field, documented isolation | Open |

## 7. Currently verified baseline (2026-12-20)

- Platform API: `134 passed, 1 skipped`.
- Web: `99 passed` across 18 files; production build succeeds.
- Runtime: all ForgeOps services up in rootless Podman; Phase 12 endpoints
  returned 200/302 as expected; Jenkins serves its login page after the Java 21
  image fix.
- Gitleaks: no leaks.
- Not verified at baseline: Kubernetes deployment, AI integration, advanced
  intelligence, Restic restore drill, full E2E lifecycle.

## 8. Acceptance sign-off

| Area | Accepted by | Date | Result | Evidence |
|---|---|---|---|---|
| Core platform | - | - | PENDING | - |
| 20 modules | - | - | PENDING | - |
| AI integration | - | - | PENDING | - |
| Advanced intelligence | - | - | PENDING | - |
| Security and governance | - | - | PENDING | - |
| Backup and recovery | - | - | PENDING | - |
| Podman deployment | - | - | PENDING | - |
| Kubernetes deployment | - | - | PENDING | - |
| Documentation | - | - | PENDING | - |
| Final audit | - | - | PENDING | - |

## 9. Prohibited claims

The following are never acceptable as completion evidence:

- "It should work" without a run.
- Mocked tests presented as real integration.
- A page or manifest that exists but is not connected or validated.
- A scan reported complete when the tool did not run.
- A backup declared verified without a restore.
- A tracker row set to COMPLETED without the ten conditions.
