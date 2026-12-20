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

const releaseColumns: Column<ReleaseEvent>[] = [
  {
    key: 'timestamp',
    header: 'Time',
    render: (event) => formatReleaseTime(event.timestamp),
  },
  {
    key: 'kind',
    header: 'Event',
    render: (event) => (
      <StatusBadge tone={event.kind === 'deploy' ? 'info' : 'warning'}>
        {event.kind === 'deploy' ? 'Deploy' : 'Rollback'}
      </StatusBadge>
    ),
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

export function ReleasesPage() {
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
      setError(err.message || 'Failed to load release history');
    } finally {
      setLoading(false);
    }
  }, [navigate]);

  useEffect(() => {
    void load();
  }, [load]);

  const events = history?.events ?? [];
  const rollbacks = events.filter((event) => event.kind === 'rollback').length;
  const current = history?.current;

  return (
    <div className="page">
      <PageHeader
        title="Release Management"
        description="Versioned Task API releases recorded by the local deployment scripts (read-only)."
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
            {loading && !history ? '—' : currentBackendLabel(current, 'serving')}
          </span>
          <StatusBadge tone={current?.available ? 'success' : 'warning'}>
            {current?.available ? 'current release target' : 'config unavailable'}
          </StatusBadge>
        </div>
        <div className="summary-card">
          <span className="summary-label">Recorded events</span>
          <span className="summary-value">{history ? history.total : '—'}</span>
          <StatusBadge tone={history?.log_available ? 'neutral' : 'warning'}>
            {history?.log_available ? 'log available' : 'log missing'}
          </StatusBadge>
        </div>
        <div className="summary-card">
          <span className="summary-label">Rollback events</span>
          <span className="summary-value">{history ? rollbacks : '—'}</span>
          <StatusBadge tone={rollbacks > 0 ? 'warning' : 'neutral'}>
            rollbacks recorded
          </StatusBadge>
        </div>
      </div>

      <Card
        title="Release history"
        subtitle="Source: deployment/releases.log (newest first, limit 100)."
      >
        <DataTable
          columns={releaseColumns}
          rows={events}
          rowKey={(event) =>
            `${event.timestamp}-${event.kind}-${event.outcome}-${event.image ?? ''}-${event.serving_port ?? ''}`
          }
          loading={loading}
          error={error ?? undefined}
          onRetry={() => void load()}
          emptyTitle="No release events"
          emptyDescription="No deployment or rollback events have been recorded yet."
        />
      </Card>
    </div>
  );
}
