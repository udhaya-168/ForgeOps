# ADR-0001: Initial Architecture for ForgeOps

- Status: Accepted
- Date: 2026-12-19
- Phase: 1 (Foundation)

## Context

The project must demonstrate an enterprise-style DevOps platform on a single
Ubuntu 22.04 laptop with limited CPU (2 cores / 4 threads), 16 GiB RAM, and an
existing rootless Podman installation. The user's goal is to learn DevOps,
DevSecOps, and SRE engineering through a real self-hosted platform.

Constraints:

- No cloud providers.
- No Docker replacement.
- No software installation or system changes without approval.
- Heavyweight tools must be introduced only when needed.
- The repository was initially a skeleton with empty directories.

## Decision

We will build ForgeOps as a phased, local-only platform:

1. Use Ubuntu 22.04 as the host platform.
2. Use rootless Podman and Podman Compose for all container runtime work.
3. Build a small Node.js/Express + PostgreSQL Task Management API first.
4. Add Git/Gitea, Jenkins, Ansible, Trivy/Gitleaks, and monitoring incrementally.
5. Treat Kubernetes/K3s as an advanced extension after the Podman platform works.
6. Keep components stopped unless needed for the active milestone.
7. Document architecture, setup, decisions, and troubleshooting in the repository.

## Alternatives considered

### Full Kubernetes from the start
Rejected: too heavy for 2 cores, premature before understanding core DevOps flow.

### Docker/Docker Compose
Rejected: user explicitly requires Podman; rootless Podman is already installed.

### Cloud-hosted CI/CD
Rejected: violates no-cloud constraint and reduces local learning/control.

### Monolithic all-services-always-running stack
Rejected: unnecessary CPU/RAM use on the laptop.

## Consequences

### Positive
- Clear, teachable progression from fundamentals to advanced topics.
- Rootless, Docker-free container workflow.
- Low cost and full local control.
- Architecture decisions are documented for portfolio and interviews.
- Resource usage can be measured and tuned.

### Negative / risks
- Older Podman 3.4.4 and podman-compose 1.6.0 may lack newer compose features;
  validate features before relying on them.
- Single host means no high availability.
- Jenkins and monitoring can be slow during builds; start/stop as needed.
- Manual service orchestration requires careful documentation.

## Verification

This ADR is accepted when:
- the core constraints are reflected in `README.md`, `AGENTS.md`, and docs;
- no implementation phase is claimed complete before testing;
- future changes that contradict this ADR require a new ADR or update.
