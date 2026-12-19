# Phase 9 — Prometheus and Grafana Monitoring

## Concept

Monitoring answers two questions: **is the system working now?** and **what
changed before it broke?** Prometheus stores time-series metrics and evaluates
queries/alerts; Grafana visualizes those queries. The Task API already exposes
`/metrics` using `prom-client`, so this phase connects that existing signal to
a durable query layer and dashboards.

## Architecture

```text
Task API :8080/metrics ─┐
Node Exporter :9100 ────┼──> Prometheus :9090 ──> Grafana :3002
                        │                         (provisioned datasource
                        └── static scrape jobs     + dashboard)
```

| File | Purpose |
|---|---|
| `containers/monitoring/compose.yml` | Prometheus, Node Exporter, and Grafana containers |
| `monitoring/prometheus/prometheus.yml` | Scrape jobs and alert rule file reference |
| `monitoring/prometheus/alerts/forgeops.yml` | API-down and high-error-rate alerts |
| `monitoring/grafana/provisioning/datasources/prometheus.yml` | Auto-configured Prometheus datasource |
| `monitoring/grafana/provisioning/dashboards/dashboards.yml` | Dashboard provider definition |
| `monitoring/grafana/dashboards/forgeops-overview.json` | Five-panel overview dashboard |

## Implementation details

All three services use `network_mode: host`, matching the existing Podman stack
because this host's Podman 3.4 cannot apply compose bridge networks. No ports
are exposed to the LAN: Prometheus listens on `127.0.0.1:9090`, Node Exporter on
`127.0.0.1:9100`, and Grafana on `127.0.0.1:3002`.

The Grafana admin password comes from `GRAFANA_ADMIN_PASSWORD` with a local-dev
default. It is a lab default, not a production secret. Named volumes preserve
Prometheus time-series data and Grafana state across restarts.

The dashboard is provisioned from JSON, so it survives container recreation and
is version-controlled like code. The `ForgeOpsAPIDown` alert fires after the
scrape target has been unreachable for 15 seconds; a second alert watches the
5xx rate over five minutes. Alert rules are also provisioned from files.

## Practical commands

Start the main stack (if it is stopped), then the monitoring stack:

```bash
podman-compose -f containers/compose.yml up -d
podman-compose -f containers/monitoring/compose.yml up -d
```

Verify each layer:

```bash
curl -fsS http://127.0.0.1:9090/-/healthy
curl -fsS http://127.0.0.1:9100/metrics | head
curl -fsS http://127.0.0.1:3002/api/health
```

Open Grafana at `http://127.0.0.1:3002` and sign in with `admin` and the value
of `GRAFANA_ADMIN_PASSWORD`. The **ForgeOps Overview** dashboard is under the
**ForgeOps** folder.

Stop only the monitoring stack with:

```bash
podman-compose -f containers/monitoring/compose.yml down
```

## Testing performed

- Prometheus health returned HTTP 200
- Both scrape targets (`forgeops-api` and `node`) reported health `up`
- `up{job="forgeops-api"}` and `up{job="node"}` both returned value `1`
- Node Exporter returned live `node_cpu_seconds_total` samples
- Grafana health returned `database: ok`, version 12.3.0
- Grafana API showed the Prometheus datasource and the provisioned dashboard
  with 5 panels
- Alert test: `ForgeOpsAPIDown` was `inactive`, Nginx was stopped briefly, the
  alert moved to `firing`, then returned to `inactive` after Nginx restarted;
  `/ready` returned HTTP 200 afterward
- Dashboard JSON validated with `python3 -m json.tool`
- Memory after startup: Prometheus 18 MB, Node Exporter 7 MB, Grafana 145 MB

## Troubleshooting

| Symptom | Likely cause | Diagnosis |
|---|---|---|
| Prometheus target shows `DOWN` | API stack is stopped | `curl http://127.0.0.1:8080/metrics` |
| `volume ... not defined in top level` | Named volume missing from compose | Add a top-level `volumes:` block |
| Grafana dashboard is empty | Provisioning path mounted incorrectly | Check the container mount against the repo path |
| Metrics disappear after restart | Anonymous/unpersisted data | Confirm named Prometheus volume is mounted at `/prometheus` |

## Interview preparation

**Beginner:** What is the difference between metrics and logs? 
**Answer:** Metrics are numeric, aggregated time series; logs are discrete
events with context. Metrics are cheap to query over long windows.

**Intermediate:** Why does the app expose `/metrics` instead of Prometheus
pushing? 
**Answer:** Pull-based scraping lets Prometheus control frequency and discover
targets; the app only needs to render a standard exposition format.

**Advanced:** What does `histogram_quantile(0.95, rate(..._bucket[5m]))`
compute? 
**Answer:** An approximate 95th-percentile latency from histogram bucket
counts over a five-minute window.

**Scenario:** Grafana shows no data but Prometheus has the series. What do you
check? 
**Answer:** Datasource UID/URL, time range, query variable labels, and whether
the dashboard panel uses the same metric names.

## Git guidance

Commit `containers/monitoring/`, `monitoring/`, `docs/monitoring.md`, and the
status/doc updates. Do not commit any Grafana database or Prometheus data
volume.
