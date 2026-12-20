import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { PageHeader } from '../components/ui/PageHeader';
import { DataTable, type Column } from '../components/ui/DataTable';
import { Button, Card, StatusBadge } from '../components/ui/primitives';
import { apiGet, type ApiError } from '../lib/api';

type AuditEvent = {
  id: number;
  created_at: string;
  actor: string;
  action: string;
  target: string | null;
  outcome: 'success' | 'failure';
  detail: string | null;
  client_ip: string | null;
};

function formatTimestamp(value: string): string {
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString();
}

const columns: Column<AuditEvent>[] = [
  {
    key: 'created_at',
    header: 'Time',
    render: (event) => formatTimestamp(event.created_at),
  },
  {
    key: 'actor',
    header: 'Actor',
    render: (event) => <strong>{event.actor}</strong>,
  },
  {
    key: 'action',
    header: 'Action',
    render: (event) => <code>{event.action}</code>,
  },
  {
    key: 'target',
    header: 'Target',
    render: (event) => event.target || '—',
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
    key: 'detail',
    header: 'Detail',
    render: (event) => <span className="muted">{event.detail || '—'}</span>,
  },
  {
    key: 'client_ip',
    header: 'Client IP',
    render: (event) => <span className="muted">{event.client_ip || '—'}</span>,
  },
];

export function AuditPage() {
  const navigate = useNavigate();
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [actionFilter, setActionFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    async (action: string) => {
      setLoading(true);
      setError(null);
      try {
        const params = new URLSearchParams({ limit: '100' });
        const trimmed = action.trim();
        if (trimmed) params.set('action', trimmed);
        const data = await apiGet<AuditEvent[]>(`/api/v1/audit?${params.toString()}`);
        setEvents(data);
      } catch (e) {
        const err = e as ApiError;
        if (err.status === 401) {
          navigate('/login', { replace: true });
          return;
        }
        setError(err.message || 'Failed to load audit events');
      } finally {
        setLoading(false);
      }
    },
    [navigate],
  );

  useEffect(() => {
    void load('');
  }, [load]);

  const applyFilter = (event: FormEvent) => {
    event.preventDefault();
    void load(actionFilter);
  };

  const clearFilter = () => {
    setActionFilter('');
    void load('');
  };

  return (
    <div className="page">
      <PageHeader
        title="Audit Logs"
        description="User activity, changes, and security-relevant actions."
        actions={
          <Button variant="secondary" onClick={() => void load(actionFilter)}>
            Refresh
          </Button>
        }
      />

      <Card
        title="Audit events"
        subtitle="Source: Platform API /api/v1/audit (newest first, limit 100)"
      >
        <form className="filter-bar" onSubmit={applyFilter}>
          <div className="filter-field">
            <label htmlFor="audit-action-filter" className="form-label">
              Filter by action
            </label>
            <input
              id="audit-action-filter"
              className="form-control"
              placeholder="e.g. user.create or auth.login"
              value={actionFilter}
              onChange={(event) => setActionFilter(event.target.value)}
              maxLength={64}
            />
          </div>
          <Button type="submit" variant="secondary">
            Apply filter
          </Button>
          {actionFilter && (
            <Button type="button" variant="ghost" onClick={clearFilter}>
              Clear
            </Button>
          )}
        </form>

        <DataTable
          columns={columns}
          rows={events}
          rowKey={(event) => String(event.id)}
          loading={loading}
          error={error ?? undefined}
          onRetry={() => void load(actionFilter)}
          emptyTitle="No audit events"
          emptyDescription="No audit events match the current filter."
        />
      </Card>
    </div>
  );
}
