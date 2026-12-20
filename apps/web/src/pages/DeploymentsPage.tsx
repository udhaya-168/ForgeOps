import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { DataTable, type Column } from '../components/ui/DataTable';
import { PageHeader } from '../components/ui/PageHeader';
import { Button, Card, StatusBadge } from '../components/ui/primitives';
import { apiGet, type ApiError } from '../lib/api';
import {
  currentBackendLabel,
  formatReleaseTime,
  formatTransfer,
  type ReleaseEvent,
  type ReleaseHistory,
} from '../lib/releases';

const deployColumns: Column<ReleaseEvent>[] = [
  {
    key: 'timestamp',
    header: 'Time',
    render: (event) => formatReleaseTime(event.timestamp),
  },
  {
    key: 'outcome',
    header: 'Outcome',
    render: (event) => (
      <StatusBadge tone={event.outcome === 'success' ? 'success' : 'error'}>
        {event.outcome}
      </StatusBadge>
    ),
  },
  {
    key: 'image',
    header: 'Image',
    render: (event) =>
      event.image ? <code>{event.image}</code> : <span className="muted">—</span>,
  },
  {
    key: 'ports',
    header: 'Ports',
    render: (event) => formatTransfer(event),
  },
  {
    key: 'detail',
    header: 'Detail',
    render: (event) => <span className="muted">{event.detail || '—'}</span>,
  },
];

export function DeploymentsPage() {
  const navigate = useNavigate();
  const [history, setHistory] = useState<ReleaseHistory | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiGet<ReleaseHistory>('/api/v1/releases');
      setHistory(data);
    } catch (e) {
      const err = e as ApiError;
      if (err.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setError(err.message || 'Failed to load deployment history');
    } finally {
      setLoading(false);
    }
  }, [navigate]);

  useEffect(() => {
    void load();
  }, [load]);

  const deployEvents =
    history?.events.filter((event) => event.kind === 'deploy') ?? [];
  const successful = deployEvents.filter((event) => event.outcome === 'success').length;
  const current = history?.current;

  return (
    <div className="page">
      <PageHeader
        title="Deployment"
        description="Blue-green Task API deployment routing and history (read-only)."
        actions={
          <Button variant="secondary" onClick={() => void load()}>
            Refresh
          </Button>
        }
      />

      <div className="summary-grid">
        <div className="summary-card">
          <span className="summary-label">Serving backend</span>
          <span className="summary-value">
            {loading && !history
              ? '—'
              : currentBackendLabel(current, 'serving')}
          </span>
          <StatusBadge tone={current?.available ? 'success' : 'warning'}>
            {current?.available ? 'receiving traffic' : 'config unavailable'}
          </StatusBadge>
        </div>
        <div className="summary-card">
          <span className="summary-label">Standby backend</span>
          <span className="summary-value">
            {loading && !history
              ? '—'
              : currentBackendLabel(current, 'standby')}
          </span>
          <StatusBadge tone={current?.available ? 'neutral' : 'warning'}>
            {current?.available ? 'promotion target' : 'config unavailable'}
          </StatusBadge>
        </div>
        <div className="summary-card">
          <span className="summary-label">Deploy events</span>
          <span className="summary-value">{history ? deployEvents.length : '—'}</span>
          <StatusBadge tone={deployEvents.length > 0 ? 'success' : 'neutral'}>
            {history ? `${successful} successful` : 'loading'}
          </StatusBadge>
        </div>
      </div>

      <Card
        title="Deployment history"
        subtitle="Source: deployment/releases.log and Nginx upstreams (newest first, limit 100)."
      >
        <DataTable
          columns={deployColumns}
          rows={deployEvents}
          rowKey={(event) =>
            `${event.timestamp}-${event.kind}-${event.outcome}-${event.image ?? ''}-${event.serving_port ?? ''}`
          }
          loading={loading}
          error={error ?? undefined}
          onRetry={() => void load()}
          emptyTitle="No deployments recorded"
          emptyDescription="No deployment events have been written to deployment/releases.log yet."
        />
      </Card>
    </div>
  );
}
