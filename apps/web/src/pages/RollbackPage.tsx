import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { DataTable, type Column } from '../components/ui/DataTable';
import { Modal } from '../components/ui/Modal';
import { PageHeader } from '../components/ui/PageHeader';
import { Button, Card, StatusBadge } from '../components/ui/primitives';
import { apiGet, apiPost, type ApiError } from '../lib/api';
import {
  actionUnavailableReason,
  currentBackendLabel,
  formatReleaseTime,
  type ReleaseActionResponse,
  type ReleaseActionStatus,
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
  const [actionStatus, setActionStatus] = useState<ReleaseActionStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const [rollbackOpen, setRollbackOpen] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [rollingBack, setRollingBack] = useState(false);
  const [rollbackError, setRollbackError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [historyData, statusData] = await Promise.all([
        apiGet<ReleaseHistory>('/api/v1/releases'),
        apiGet<ReleaseActionStatus>('/api/v1/releases/actions'),
      ]);
      setHistory(historyData);
      setActionStatus(statusData);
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

  const openRollback = () => {
    setConfirmed(false);
    setRollbackError(null);
    setRollbackOpen(true);
  };

  const closeRollback = () => {
    if (rollingBack) return;
    setRollbackOpen(false);
    setRollbackError(null);
  };

  const submitRollback = async () => {
    if (rollingBack || !confirmed) return;
    setRollingBack(true);
    setRollbackError(null);
    setActionError(null);
    setNotice(null);
    try {
      const result = await apiPost<ReleaseActionResponse>(
        '/api/v1/releases/rollback',
        { confirm: true },
      );
      if (result.outcome === 'success') {
        setNotice(`Rollback succeeded: ${result.detail}`);
      } else {
        setActionError(`Rollback failed: ${result.detail}`);
      }
      setRollbackOpen(false);
      setConfirmed(false);
      await load();
    } catch (e) {
      const err = e as ApiError;
      if (err.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setRollbackError(err.message || 'Rollback request failed');
    } finally {
      setRollingBack(false);
    }
  };

  const rollbacks =
    history?.events.filter((event) => event.kind === 'rollback') ?? [];
  const current = history?.current;
  const unavailableReason = actionStatus
    ? actionUnavailableReason(actionStatus, 'rollback')
    : null;

  return (
    <div className="page">
      <PageHeader
        title="Rollback"
        description="Rollback history, current standby backend, and guarded rollback action."
        actions={
          <>
            <Button variant="secondary" onClick={() => void load()}>
              Refresh
            </Button>
            {actionStatus?.can_rollback && (
              <Button variant="primary" onClick={openRollback}>
                Rollback
              </Button>
            )}
          </>
        }
      />

      {notice && (
        <div className="notice notice-success" role="status">
          {notice}
        </div>
      )}
      {actionError && (
        <div className="notice notice-error" role="alert">
          {actionError}
        </div>
      )}
      {unavailableReason && (
        <div className="notice" role="status">
          {unavailableReason}
        </div>
      )}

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
        subtitle="Source: deployment/releases.log (newest first)."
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

      <Modal
        open={rollbackOpen}
        title="Roll back deployment"
        onClose={closeRollback}
        footer={
          <>
            <Button variant="ghost" onClick={closeRollback} disabled={rollingBack}>
              Cancel
            </Button>
            <Button
              variant="danger"
              onClick={() => void submitRollback()}
              disabled={rollingBack || !confirmed}
            >
              {rollingBack ? 'Rolling back…' : 'Rollback'}
            </Button>
          </>
        }
      >
        <div>
          {rollbackError && (
            <div className="form-error" role="alert">
              {rollbackError}
            </div>
          )}
          <p className="muted">
            Swap Nginx traffic back to the standby backend, verify the service,
            and remove the candidate container.
          </p>
          <label className="form-check">
            <input
              type="checkbox"
              checked={confirmed}
              onChange={(event) => setConfirmed(event.target.checked)}
              disabled={rollingBack}
            />
            I understand this switches live traffic to the standby backend.
          </label>
        </div>
      </Modal>
    </div>
  );
}
