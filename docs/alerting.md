# Alerting

## Concept

Prometheus evaluates alert rules, but it does not deliver notifications.
**Alertmanager** receives firing alerts, deduplicates them, groups them and
routes them to receivers (webhook, email, Slack, PagerDuty...). **Blackbox
Exporter** complements this by actively probing HTTP endpoints, so availability
is measured from the outside instead of relying on each service to expose
metrics.

## Architecture

```mermaid
flowchart LR
    subgraph Services[ForgeOps services]
        API[API :8080]
        GITEA[Gitea :3001]
        JENKINS[Jenkins :8082]
        GRAFANA[Grafana :3002]
        LOKI[Loki :3100]
        PROM[Prometheus :9090]
        AM[Alertmanager :9093]
    end
    BB[Blackbox Exporter :9115]
    PROM -->|probe each HTTP target| BB
    BB -->|probe_success| PROM
    PROM -->|alert rules| AM
    AM -->|webhook| SINK[Alert sink :9095]
    SINK --> LOG[(notifications.log)]
```

## Files

| File | Purpose |
|---|---|
| `monitoring/prometheus/prometheus.yml` | Alertmanager target, Loki/Alertmanager scrapes, blackbox probe job |
| `monitoring/prometheus/alerts/forgeops.yml` | 6 alert rules |
| `monitoring/alertmanager/alertmanager.yml` | Grouping, routing, webhook receiver, inhibition |
| `monitoring/alertmanager/webhook-sink.py` | Local notification receiver that writes a log |
| `monitoring/blackbox/blackbox.yml` | `http_2xx` probe module |
| `containers/monitoring/compose.yml` | alertmanager, blackbox-exporter and alert-sink services |

## Alert rules

| Alert | Condition | Severity |
|---|---|---|
| `ForgeOpsAPIDown` | API scrape target down 15s | critical |
| `ForgeOpsHighErrorRate` | 5xx ratio > 5% for 1m | warning |
| `ForgeOpsServiceDown` | Any HTTP probe failing 1m | critical |
| `ForgeOpsDiskSpaceLow` | Root filesystem < 15% free 5m | warning |
| `ForgeOpsDiskSpaceCritical` | Root filesystem < 5% free 2m | critical |
| `ForgeOpsMemoryPressure` | Available memory < 10% 5m | warning |

Probed services: API, Gitea, Jenkins, Grafana, Loki, Prometheus, Alertmanager.

## Resource usage (measured)

| Service | Memory |
|---|---|
| Alertmanager | 18 MB |
| Blackbox Exporter | 15 MB |
| Alert sink | 10 MB |
| **Total** | **~43 MB** |

## Practical commands

```bash
podman-compose -f containers/monitoring/compose.yml up -d
curl -fsS http://127.0.0.1:9093/-/healthy
curl -fsS http://127.0.0.1:9093/api/v2/alerts | jq
curl -G -s http://127.0.0.1:9090/api/v1/rules | jq '.data.groups[].rules[].name'
cat monitoring/alertmanager/notifications.log
```

Alertmanager UI: `http://127.0.0.1:9093`.

## Testing performed

Controlled failure: `forgeops-gitea` was stopped.

1. Blackbox probe to `http://127.0.0.1:3001/api/healthz` failed.
2. `ForgeOpsServiceDown` moved `pending` → `firing` after ~74 s.
3. Alertmanager listed the alert as active with the correct instance label.
4. The webhook sink recorded: `firing ForgeOpsServiceDown severity=critical`.
5. Gitea was restarted; the probe recovered.
6. The sink recorded `resolved` after ~30 s and all rules returned to
   `inactive`.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Alert fires but no notification | Receiver unreachable | Check `curl http://127.0.0.1:9095/` and sink container logs |
| Probe `up` but `probe_success` 0 | HTTP endpoint returned non-2xx | Check the target URL and `follow_redirects` |
| Alert stuck `pending` | `for:` not elapsed | Wait; check rule evaluation interval |
| Prometheus has no Alertmanager | Old config | Restart Prometheus after editing `prometheus.yml` |
| Duplicate notifications | Grouping too fine | Adjust `group_by` / `group_interval` |

## Interview preparation

**Beginner:** Why have both Prometheus and Alertmanager?
**Answer:** Prometheus evaluates rules; Alertmanager deduplicates, groups, inhibits and routes notifications.

**Intermediate:** What does `probe_success` measure?
**Answer:** Whether Blackbox Exporter could perform the configured probe (for HTTP: a successful request matching expectations).

**Advanced:** Why probe from outside instead of trusting the service's own metrics?
**Answer:** A service can report itself healthy while being unreachable; external probes test the actual user path.

**Scenario:** Alerts fire every few minutes for a flapping service. How do you reduce noise?
**Answer:** Increase `for:`, group related alerts, add inhibition rules, and fix the underlying instability.
