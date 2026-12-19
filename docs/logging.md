# Centralized Logging

## Concept

Metrics tell you *that* something is wrong; logs tell you *what*. Centralized
logging ships logs from every service into one searchable store so you can
filter by service, severity and time, and correlate a deployment with the
errors that followed it.

## Technology selection

| Option | Resource cost | Verdict |
|---|---|---|
| journald only (current before this phase) | 0 | Not centralized; no correlation across services |
| Elasticsearch/OpenSearch + Kibana | 1–2 GB+ RAM | Rejected: heavyweight for 15 GiB host |
| **Loki + Promtail + Grafana** | ~115 MB measured | **Chosen:** reuses Grafana, filesystem storage, label-based indexing |
| Vector + Loki | ~60 MB | Viable alternative; Promtail already integrates with journald simply |

Tradeoff: Loki indexes labels, not full text, so it is cheap to run but a
search like `|= "error"` scans chunks. That is acceptable at lab scale.

## Architecture

```mermaid
flowchart LR
    subgraph Containers[Rootless Podman containers]
        API[forgeops-api]
        J[Jenkins]
        G[Gitea]
        O[other services]
    end
    API & J & G & O -->|log driver journald| JRN[User systemd journal<br/>/var/log/journal]
    JRN -->|mounted read-only| PT[Promtail :9080]
    PT -->|Loki push API| LOKI[Loki :3100<br/>7-day retention]
    LOKI --> GRAF[Grafana :3002]
```

Key detail: rootless containers write to the **user** journal, not the system
journal. The journal files are readable by user 1000 through ACLs; inside a
rootless container UID 0 maps to that same host user, which is why Promtail
runs as root in its own user namespace.

## Files

| File | Purpose |
|---|---|
| `containers/monitoring/compose.yml` | `loki` and `promtail` services plus volumes |
| `monitoring/loki/loki-config.yml` | Single-binary Loki: filesystem storage, TSDB schema, 7-day retention |
| `monitoring/promtail/promtail-config.yml` | Journald scrape, container/image labels, Loki client |
| `monitoring/grafana/provisioning/datasources/loki.yml` | Grafana Loki datasource |
| `monitoring/grafana/dashboards/forgeops-logs.json` | Logs dashboard: all containers + errors |

## Resource usage (measured)

| Service | Memory |
|---|---|
| Loki | 91 MB |
| Promtail | 23 MB |
| **Total added** | **~115 MB** |

## Practical commands

```bash
# Start the monitoring stack (Prometheus, Grafana, Loki, Promtail, Node Exporter)
podman-compose -f containers/monitoring/compose.yml up -d

podman ps --format '{{.Names}} {{.Status}}' | grep -E 'loki|promtail'
podman logs --tail 20 forgeops-promtail
```

Query from the shell (last 15 minutes):

```bash
now=$(date +%s)
curl -G -s http://127.0.0.1:3100/loki/api/v1/query_range \
  --data-urlencode 'query={container="forgeops-api"}' \
  --data-urlencode "start=$(( (now-900) * 1000000000 ))" \
  --data-urlencode "end=$(( now * 1000000000 ))" \
  --data-urlencode 'limit=20' | jq '.data.result[].values'
```

In Grafana (`http://127.0.0.1:3002` → Explore → Loki):

```logql
{container=~"forgeops-.+"}                          # all ForgeOps containers
{container="forgeops-api"} | json                   # parse Pino JSON fields
{container=~"forgeops-.+"} |~ "(?i)(error|fatal)"    # errors only
{container="forgeops-api"} |= "postgres"             # database-related lines
{container=~"forgeops-.+"} | json | level >= 40      # warn/error by Pino level
```

## Retention

Loki keeps logs for **7 days** (`limits_config.retention_period: 168h`) and the
compactor deletes expired chunks. Ingestion is capped at 4 MB/s per tenant.
The data volume is `monitoring_forgeops-loki-data`; it does not grow without
bounds.

## Testing performed

- Promtail shipped journald container logs to Loki with no recent collector
  errors.
- `{container="forgeops-api"}` returned 200 lines immediately.
- A fresh `GET /version` request appeared in Loki within seconds, proving the
  full pipeline end to end.
- Grafana exposed the Loki datasource and proxied a label query successfully.
- Grafana lists both the `ForgeOps Logs` and `ForgeOps Overview` dashboards.
- Retention and compactor deletion are enabled in the running configuration.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Promtail: `dial tcp <lan-ip>:9096: connection refused` | Loki advertised the host LAN address for its internal ring | Set `common.instance_addr: 127.0.0.1` |
| No logs in Loki | Journal not readable in the container | Check `/var/log/journal` mount and journal ACLs |
| Only old logs appear | Positions file advanced | Delete `/positions/positions.yaml` and restart Promtail |
| Logs disappear after 7 days | Retention working as designed | Increase `retention_period` only with a disk check |
| Grafana shows no Loki datasource | Grafana not restarted after provisioning file added | Restart Grafana |

## Interview preparation

**Beginner:** Why centralize logs at all?
**Answer:** One searchable place across services, with retention and correlation instead of SSH-ing into each machine.

**Intermediate:** Why does Loki not index the log text?
**Answer:** Full-text indexing is what makes Elasticsearch heavy; Loki indexes only labels and scans compressed chunks, trading query speed for much lower cost.

**Advanced:** What is the difference between a log label and a parsed field?
**Answer:** Labels are indexed stream identity (container, job); parsed fields (`| json`) are extracted at query time from the line itself.

**Scenario:** Jenkins fails after a deployment but the API looks healthy. How do logs help?
**Answer:** Filter by time around the deployment in `{container=~"forgeops-.+"}` and compare pipeline, API and database errors; the deployment timestamp from `deployment/releases.log` anchors the window.
