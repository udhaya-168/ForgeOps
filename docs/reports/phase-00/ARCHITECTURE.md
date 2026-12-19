# ForgeOps Architecture

This document describes the **current** architecture and the **target**
architecture. The detailed original design remains in
[../architecture.md](../architecture.md).

## 1. Current architecture (as built)

```mermaid
flowchart TB
    DEV[Developer] -->|git push| GITEA[Gitea 127.0.0.1:3001]
    GITEA -->|webhook token=forgeops| JENKINS[Jenkins 127.0.0.1:8082]
    JENKINS -->|checkout| GITEA
    JENKINS --> TESTS[Unit tests<br/>node:test in node:22-alpine]
    JENKINS --> GL[Gitleaks secret scan]
    JENKINS --> TR[Trivy image scan]
    JENKINS --> BUILD[Podman image build]
    BUILD -->|podman-compose| STACK
    subgraph STACK[ForgeOps runtime]
        NGINX[Nginx 127.0.0.1:8080]
        API[Task API 127.0.0.1:3000]
        PG[(PostgreSQL<br/>127.0.0.1:5432)]
    end
    NGINX --> API
    API --> PG
    PROM[Prometheus :9090] -->|scrape /metrics| NGINX
    PROM -->|scrape :9100| NE[Node Exporter :9100]
    GRAFANA[Grafana :3002] --> PROM
    LOKI[Loki :3100] --> GRAFANA
    PT[Promtail] -->|journald container logs| LOKI
    JENKINS -.->|mounted socket<br/>high privilege| PODMAN[Rootless Podman API]
```

All ports are loopback-only. Everything runs on one Ubuntu 22.04 host with
rootless Podman 3.4.4.

## 2. Target architecture (20 modules)

```mermaid
flowchart LR
    subgraph DEV[Developer experience]
        PORTAL[Self-service portal<br/>FastAPI + React]
        GIT[Git / Gitea]
    end

    subgraph DELIVERY[Delivery]
        JENKINS[Jenkins CI/CD]
        REGISTRY[Gitea registry]
        ANSIBLE[Ansible]
    end

    subgraph QUALITY[Quality and security]
        TESTS[Unit / integration tests]
        GITLEAKS[Gitleaks]
        TRIVY[Trivy]
        SONAR[SonarQube CE optional]
        SBOM[SBOM + Cosign]
    end

    subgraph RUNTIME[Runtime]
        NGINX[Nginx + TLS]
        API[Node API + future FastAPI app]
        PG[(PostgreSQL)]
    end

    subgraph OPS[Operations]
        PROM[Prometheus + exporters]
        GRAFANA[Grafana]
        LOKI[Loki + collector]
        AM[Alertmanager]
        RESTIC[Restic backups]
        AUDIT[Audit and reports]
    end

    GIT --> JENKINS --> TESTS --> QUALITY --> REGISTRY --> ANSIBLE --> RUNTIME
    RUNTIME --> PROM --> GRAFANA
    PROM --> AM
    LOKI --> GRAFANA
    PORTAL --> JENKINS
    PORTAL --> PROM
    RESTIC --> PG
    AUDIT --> GIT
    AUDIT --> JENKINS
```

## 3. Component inventory

| Component | Address | Purpose |
|---|---|---|
| Task API | 127.0.0.1:3000 (via Nginx 8080) | Application |
| PostgreSQL | 127.0.0.1:5432 | Persistence |
| Nginx | 127.0.0.1:8080 | Reverse proxy / blue-green |
| Gitea | 127.0.0.1:3001, SSH 2222 | Source control |
| Jenkins | 127.0.0.1:8082 | CI/CD |
| Grafana | 127.0.0.1:3002 | Dashboards |
| Prometheus | 127.0.0.1:9090 | Metrics |
| Node Exporter | 127.0.0.1:9100 | Host metrics |
| Loki | 127.0.0.1:3100 | Log storage (in progress) |
| Promtail | 127.0.0.1:9080 | Log collector (in progress) |

## 4. Data flows

- **Delivery:** commit → Gitea webhook → Jenkins → tests/scans → image build
  → compose deploy → health verification.
- **Deployment:** `scripts/deploy.sh` starts a candidate on the standby port,
  health-checks it directly, swaps the Nginx upstream, then verifies through
  Nginx. `scripts/rollback.sh` reverses the swap.
- **Observability:** API and host expose metrics → Prometheus → Grafana;
  container logs → journald → Promtail → Loki → Grafana.
- **Recovery:** `scripts/backup.sh` dumps PostgreSQL, archives Gitea/Jenkins
  and bundles Git; `scripts/restore.sh` verifies and restores, with a safe
  scratch-database test.

## 5. Design principles

1. Podman-first, no Docker, no cloud.
2. Loopback-only exposure.
3. Rootless containers, non-root application user.
4. Every feature tested before it is marked complete.
5. Lightweight services, measured after each addition.
6. Reproducible configuration stored in Git.
