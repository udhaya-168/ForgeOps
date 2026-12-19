# ForgeOps Development Roadmap

This roadmap adapts the proposed 16-phase enterprise plan to what already
exists. Completed phases are not rebuilt. The detailed historical record stays
in [../../learning/learning-roadmap.md](../../learning/learning-roadmap.md).

## Already complete (equivalent to proposed phases 00–13 in part)

| Proposed phase | Status | Evidence |
|---|---|---|
| 00 Environment and repository audit | Done | This report set |
| 01 Infrastructure foundation | Done | Ubuntu 22.04, rootless Podman, documented ports |
| 02 Git and Gitea | Done core | Gitea with webhook and dual remotes |
| 03 Application development | Done core (Node.js) | Task API + PostgreSQL |
| 04 Podman containerization | Done | Compose stacks, rootless |
| 05 Container registry | **Not started** | No registry configured |
| 06 Jenkins CI | Done | Builds 9–12 SUCCESS |
| 07 Jenkins CD | Done core | Deploy + verify stages |
| 08 Ansible automation | Done basic | 3 playbooks in a container |
| 09 DevSecOps integration | Partial | Gitleaks, Trivy; no SonarQube/SBOM/signing |
| 10 Advanced deployment | Done core | Blue-green + rollback |
| 11 Nginx and TLS | Partial | Nginx done; no TLS |
| 12 Prometheus monitoring | Done core | API + host scraping |
| 13 Grafana and logging | In progress | Grafana done; Loki/Promtail uncommitted |
| 14 Reliability engineering | Partial | 2 alerts; no Alertmanager, no SLOs |
| 15 Backup and governance | Partial | Backup/restore tested; no Restic, no RBAC/audit |
| 16 Developer portal | Not started | |

## Next phases (recommended order, resource-aware)

### Next 1 — Finish observability baseline (low cost)
1. Complete and verify centralized logging (Loki + Promtail), commit it.
2. Add Alertmanager (~25 MB) and route the existing alert rules.
3. Add Postgres exporter and cAdvisor-style container metrics.
4. Add service availability alerts for Jenkins, Gitea, Grafana, Loki.

### Next 2 — Release and supply chain (medium cost)
5. Enable the Gitea container registry; push/pull versioned images.
6. Release management: tags, release notes, release manifests, deploy the
   exact image the pipeline built.
7. SBOM generation (Syft) and image signing/verification (Cosign).
8. Optional: SonarQube Community Build as a profile (~2 GB RAM) only when
   other services are stopped.

### Next 3 — Environments and promotion (medium cost)
9. Development and staging simulations (separate ports/volumes).
10. Deployment promotion with an approval gate.
11. Canary simulation (weighted upstream) with metric thresholds.
12. Rolling deployment simulation.

### Next 4 — Reliability and governance (low–medium cost)
13. SLIs/SLOs and a DORA metrics dashboard from real Jenkins/release data.
14. RBAC in Gitea/Jenkins; audit trail and security finding history.
15. Restic-based encrypted backups with scheduling and retention.
16. Incident records and post-incident reports.

### Next 5 — Platform (high cost, optional)
17. Self-service developer portal (FastAPI backend first; React UI only if
    it adds value beyond Gitea/Jenkins/Grafana).
18. Optional FastAPI sample application as a second pipeline target.

## Rules for every phase

1. Inspect before changing.
2. Explain the concept and architecture.
3. Implement on a feature branch.
4. Test and verify with real evidence.
5. Document and update `PROJECT-STATUS.md`.
6. Measure memory before and after.
7. Get approval before installing new services.

## Resource gates

| Addition | Approx. RAM | Decision |
|---|---|---|
| Alertmanager | ~25 MB | Safe |
| postgres-exporter | ~20 MB | Safe |
| cAdvisor | ~30–60 MB | Safe |
| Loki + collector | ~150–300 MB | Safe with retention |
| Gitea registry | 0 (feature of Gitea) | Safe |
| SonarQube CE | ~2 GB+ | Optional profile only |
| React dev server | ~100–300 MB | Optional |
