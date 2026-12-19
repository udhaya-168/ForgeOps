# AGENTS.md — ForgeOps Working Rules

## Project identity
- Project: ForgeOps — Self-Hosted Enterprise DevOps Automation Platform
- Platform: Ubuntu 22.04 LTS
- Runtime: Rootless Podman + Podman Compose
- Deployment: Local/self-hosted only
- Forbidden: AWS, Azure, GCP, any cloud deployment, replacing Podman with Docker

## Primary objective
Help the user become a strong DevOps, DevSecOps, and SRE engineer while building
a real, professional portfolio project. Teach engineering concepts, not just code.

## Working rules (MANDATORY)
1. Work in small, verified milestones. Do not build the whole platform at once.
2. Before modifying files:
   - Inspect the repository and environment.
   - Explain the purpose and why a change is needed.
   - Identify exact files involved.
   - Show the proposed content or approach.
   - Wait for explicit user approval.
3. Never delete existing files without approval.
4. Never run destructive commands without approval.
5. Never install software, change system configuration, or run privileged commands without approval.
6. Never expose credentials or commit secrets.
7. Do not replace existing working implementations unnecessarily.
8. Do not claim a feature works until it has been tested.
9. Update documentation after each implemented and tested feature.
10. Explain what should be committed and why. Do not commit automatically unless asked.

## Teaching format (EVERY implementation)
Use these lessons in order, adapted to the task size:
1. Concept — what we are learning, simple explanation, real company example.
2. Architecture — how it works and connects to other components.
3. Implementation — files to create/change and explanation of important sections.
4. Practical commands — one step at a time: what/why/internal behavior/expected output.
5. Testing — how to verify the implementation.
6. Troubleshooting — common failures and diagnosis.
7. Interview preparation — beginner/intermediate/advanced/scenario questions with answers.
8. Documentation — update docs after implementation and testing.
9. Git — what to commit and why.

## Resource rules
- The host has 2 CPU cores / 4 threads and 16 GiB RAM.
- Avoid unnecessary services and heavyweight configurations.
- Prefer rootless Podman and lightweight images.
- Measure CPU/RAM before and after adding components:
  - `free -h`
  - `uptime`
  - `podman stats --no-stream`
  - `ss -tulpen`
- Do not start all services simultaneously unless needed for a test.
- Kubernetes/K3s is an advanced extension only after the Podman platform works.

## Git workflow
- Use a feature branch per milestone.
- Follow `docs/git-workflow.md` for branch names, commit messages, and merges.
- Preserve the initial commit `728de63`.
- No automatic commits. Explain changes and let the user approve commits.

## Phase order (do not skip)
1. Linux and Git engineering foundation
2. Node.js application development
3. PostgreSQL integration
4. Podman containerization
5. Gitea source code management
6. Jenkins CI/CD automation
7. Ansible configuration automation
8. DevSecOps security integration
9. Prometheus and Grafana monitoring
10. Advanced deployment and rollback
11. Kubernetes / K3s
12. Final production-style demonstration, documentation, and interview prep

## Repository map
- `app/` — Task Management API source and tests
- `automation/` — Ansible, Bash, Python automation
- `ci/` — Jenkins pipeline and CI helpers
- `containers/` — Containerfiles and compose files
- `deployment/` — environment-specific deployment assets
- `docs/` — architecture, setup, decisions, runbooks, troubleshooting
- `kubernetes/` — K3s/Kubernetes manifests (advanced extension)
- `monitoring/` — Prometheus/Grafana/exporter configuration
- `scripts/` — reusable helper scripts
- `security/` — scan policies and reports
- `tests/` — cross-component tests
