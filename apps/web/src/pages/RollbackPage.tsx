import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { DataTable, type Column } from '../components/ui/DataTable';
import { PageHeader } from '../components/ui/PageHeader';
import { Button, Card, StatusBadge } from '../components/ui/primitives';
import { apiGet, type ApiError } from '../lib/api';
import {
  currentBackendLabel,
  formatReleaseTime,
  type ReleaseEvent,
  type ReleaseHistory,
} from '../lib/releases';

const rollbackColumns: Column<ReleaseEvent>[] = [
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
    key: 'serving_port',
    header: 'Serving port',
    render: (event) =>
      event.serving_port !== null ? String(event.serving_port) : '—',
  },
  {
    key: 'retired_port',
    header: 'Retired port',
    render: (event) =>
      event.retired_port !== null ? String(event.retired_port) : '—',
  },
  {
    key: 'detail',
    header: 'Detail',
    render: (event) => <span className="muted">{event.detail || '—'}</span>,
  },
];

export function RollbackPage() {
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
      setError(err.message || 'Failed to load rollback history');
    } finally {
      setLoading(false);
    }
  }, [navigate]);

  useEffect(() => {
    void load();
  }, [load]);

  const rollbacks =
    history?.events.filter((event) => event.kind === 'rollback') ?? [];
  const current = history?.current;

  return (
    <div className="page">
      <PageHeader
        title="Rollback"
        description="Rollback history and the current standby backend (read-only)."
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
            {current?.available ? 'receiving traffic' : 'config unavailable'}
          </StatusBadge>
        </div>
        <div className="summary-card">
          <span className="summary-label">Standby backend</span>
          <span className="summary-value">
            {loading && !history ? '—' : currentBackendLabel(current, 'standby')}
          </span>
          <StatusBadge tone={current?.available ? 'neutral' : 'warning'}>
            {current?.available ? 'rollback target' : 'config unavailable'}
          </StatusBadge>
        </div>
        <div className="summary-card">
          <span className="summary-label">Rollback events</span>
          <span className="summary-value">{history ? rollbacks.length : '—'}</span>
          <StatusBadge tone={rollbacks.length > 0 ? 'warning' : 'neutral'}>
            recorded
          </StatusBadge>
        </div>
      </div>

      <Card
        title="Rollback history"
        subtitle="Source: deployment/releases.log (newest first). Execution remains manual via scripts/rollback.sh until guarded controls are added."
      >
        <DataTable
          columns={rollbackColumns}
          rows={rollbacks}
          rowKey={(event) =>
            `${event.timestamp}-${event.kind}-${event.outcome}-${event.serving_port ?? ''}-${event.retired_port ?? ''}`
          }
          loading={loading}
          error={error ?? undefined}
          onRetry={() => void load()}
          emptyTitle="No rollbacks recorded"
          emptyDescription="No rollback events have been written to deployment/releases.log yet."
        />
      </Card>
    </div>
  );
}
