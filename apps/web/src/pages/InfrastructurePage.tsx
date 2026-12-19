import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, EmptyState, Spinner, StatusBadge, Button } from '../components/ui/primitives';
import { PageHeader } from '../components/ui/PageHeader';
import { apiGet, type ApiError } from '../lib/api';

type Metrics = {
  hostname?: string;
  os?: string;
  machine?: string;
  cpu_cores?: number;
  load_1?: number;
  load_5?: number;
  load_15?: number;
  memory_total_bytes?: number;
  memory_used_bytes?: number;
  memory_used_percent?: number;
  disk_total_bytes?: number;
  disk_used_bytes?: number;
  disk_used_percent?: number;
  uptime_seconds?: number;
};

function fmtBytes(v?: number) {
  if (v == null) return '—';
  const gib = v / (1024 ** 3);
  if (gib >= 1) return `${gib.toFixed(1)} GiB`;
  const mib = v / (1024 ** 2);
  return `${mib.toFixed(0)} MiB`;
}

function fmtUptime(seconds?: number) {
  if (seconds == null) return '—';
  const d = Math.floor(seconds / 86400);
  const h = Math.floor((seconds % 86400) / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  if (d > 0) return `${d}d ${h}h ${m}m`;
  return `${h}h ${m}m`;
}

function toneForPercent(p?: number) {
  if (p == null) return 'neutral' as const;
  if (p >= 90) return 'error' as const;
  if (p >= 75) return 'warning' as const;
  return 'success' as const;
}

export function InfrastructurePage() {
  const navigate = useNavigate();
  const [m, setM] = useState<Metrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiGet<Metrics>('/api/v1/infrastructure/metrics');
      setM(data);
    } catch (e) {
      const err = e as ApiError;
      if (err.status === 401) { navigate('/login', { replace: true }); return; }
      setError(err.message || 'Failed to load infrastructure metrics');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, []);

  return (
    <div className="page">
      <PageHeader title="Infrastructure" description="Host metrics from Prometheus/node-exporter." actions={<Button variant="secondary" onClick={load}>Refresh</Button>} />

      {loading && <Spinner label="Loading infrastructure metrics…" />}
      {!loading && error && <div className="error-state" role="alert"><p>{error}</p></div>}
      {!loading && !error && !m && <EmptyState title="No metrics" description="No infrastructure metrics available." />}

      {!loading && !error && m && (
        <>
          <div className="summary-grid">
            <div className="summary-card">
              <span className="summary-label">CPU cores</span>
              <span className="summary-value">{m.cpu_cores ?? '—'}</span>
              <span className="muted">Load: {m.load_1?.toFixed(2) ?? '—'} / {m.load_5?.toFixed(2) ?? '—'} / {m.load_15?.toFixed(2) ?? '—'}</span>
            </div>
            <div className="summary-card">
              <span className="summary-label">Memory used</span>
              <span className="summary-value">{m.memory_used_percent != null ? `${m.memory_used_percent}%` : '—'}</span>
              <StatusBadge tone={toneForPercent(m.memory_used_percent)}>{fmtBytes(m.memory_used_bytes)} / {fmtBytes(m.memory_total_bytes)}</StatusBadge>
            </div>
            <div className="summary-card">
              <span className="summary-label">Disk used (/)</span>
              <span className="summary-value">{m.disk_used_percent != null ? `${m.disk_used_percent}%` : '—'}</span>
              <StatusBadge tone={toneForPercent(m.disk_used_percent)}>{fmtBytes(m.disk_used_bytes)} / {fmtBytes(m.disk_total_bytes)}</StatusBadge>
            </div>
            <div className="summary-card">
              <span className="summary-label">Uptime</span>
              <span className="summary-value">{fmtUptime(m.uptime_seconds)}</span>
              <span className="muted">{m.hostname || '—'}</span>
            </div>
          </div>

          <Card title="Host" subtitle="Source: Prometheus node-exporter metrics">
            <div className="table-wrap">
              <table className="data-table">
                <tbody>
                  <tr><th>Hostname</th><td>{m.hostname || '—'}</td></tr>
                  <tr><th>OS</th><td>{m.os || '—'}</td></tr>
                  <tr><th>Architecture</th><td>{m.machine || '—'}</td></tr>
                  <tr><th>CPU cores</th><td>{m.cpu_cores ?? '—'}</td></tr>
                  <tr><th>Load (1/5/15)</th><td>{m.load_1?.toFixed(2) ?? '—'} / {m.load_5?.toFixed(2) ?? '—'} / {m.load_15?.toFixed(2) ?? '—'}</td></tr>
                  <tr><th>Memory</th><td>{fmtBytes(m.memory_used_bytes)} / {fmtBytes(m.memory_total_bytes)} ({m.memory_used_percent ?? '—'}%)</td></tr>
                  <tr><th>Disk (/)</th><td>{fmtBytes(m.disk_used_bytes)} / {fmtBytes(m.disk_total_bytes)} ({m.disk_used_percent ?? '—'}%)</td></tr>
                  <tr><th>Uptime</th><td>{fmtUptime(m.uptime_seconds)}</td></tr>
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
