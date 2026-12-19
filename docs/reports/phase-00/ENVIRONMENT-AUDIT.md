# ForgeOps Phase 00 — Environment Audit

| Field | Value |
|---|---|
| Date | 2026-12-19 |
| Host | udhai-devlab |
| Type | Read-only environment inspection |
| Changes | None (no installs, no configuration changes) |

## 1. Operating system

| Item | Value |
|---|---|
| Distribution | Ubuntu 22.04.5 LTS |
| Kernel | 6.8.0-149-generic |
| Architecture | x86_64 |

## 2. Hardware

| Item | Value |
|---|---|
| CPU | Intel Core i5-5300U @ 2.30 GHz |
| Cores / threads | 2 cores, 4 threads |
| RAM | 15 GiB total |
| Swap | 16 GiB |
| Root storage | 94 GB total, 14 GB used, 75 GB free (16%) |

## 3. Installed tooling (observed)

| Tool | Version | Notes |
|---|---|---|
| Git | 2.34.1 | |
| Java | OpenJDK 17.0.21 | Jenkins runs in a container |
| Podman | 3.4.4 (rootless) | Old release: some compose networking features fail |
| podman-compose | 1.6.0 (pipx) | |
| Python | 3.10.12 | |
| Node.js | 22.24.0 | |
| npm | 10.9.9 | |
| curl | 7.81.0 | |
| jq | 1.6 | |
| kubectl | present | Host also has a `k3s.service`; not part of ForgeOps |
| restic, cosign, syft, trivy | not installed on host | Trivy/Gitleaks run as containers |

## 4. Current runtime

| Item | Value |
|---|---|
| Running containers | 10 (api, postgres, nginx, gitea, jenkins, prometheus, grafana, node-exporter, loki, promtail) |
| Container images | 146 entries, 48.73 GB, 45.75 GB reclaimable |
| Volumes | 8 |
| Memory in use | ~7.2 GiB of 15 GiB (≈7.2 GiB available) |
| Load average | ~2 on 4 threads |

## 5. Capability assessment

**Strengths**

- Podman and podman-compose are already installed and working.
- Java 17 and Node 22 are available.
- 75 GB free disk and ~7 GiB usable RAM are enough for the current stack.
- All required base tools (git, python, jq, curl) are present.

**Constraints**

- Podman 3.4.4 is old; compose-defined bridge networks fail on this host
  (CNI firewall plugin mismatch), so services use host networking with
  fixed loopback ports.
- 2 physical cores: heavy build and security scans must not run in parallel
  with the whole observability stack.
- SonarQube Community Build alone typically needs 2+ GB RAM; it must be
  optional and staged.
- Images already consume 48.73 GB; cleanup policy is needed before adding more.

## 6. Recommendations

1. Keep rootless Podman; do not upgrade the host system without approval.
2. Introduce new services one at a time and measure memory after each.
3. Add image cleanup (`podman image prune`) as a documented operation.
4. Treat SonarQube, the React portal and extra environments as optional
   profiles.
