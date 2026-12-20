import { useCallback, useEffect, useState, type FormEvent } from 'react';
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
  formatTransfer,
  type ReleaseActionResponse,
  type ReleaseActionStatus,
  type ReleaseEvent,
  type ReleaseHistory,
} from '../lib/releases';

const VERSION_PATTERN = /^[A-Za-z0-9][A-Za-z0-9._-]*$/;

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
  const [actionStatus, setActionStatus] = useState<ReleaseActionStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const [deployOpen, setDeployOpen] = useState(false);
  const [version, setVersion] = useState('');
  const [confirmed, setConfirmed] = useState(false);
  const [deploying, setDeploying] = useState(false);
  const [deployError, setDeployError] = useState<string | null>(null);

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
      setError(err.message || 'Failed to load deployment history');
    } finally {
      setLoading(false);
    }
  }, [navigate]);

  useEffect(() => {
    void load();
  }, [load]);

  const trimmedVersion = version.trim();
  const versionInvalid =
    trimmedVersion !== '' && !VERSION_PATTERN.test(trimmedVersion);

  const openDeploy = () => {
    setVersion('');
    setConfirmed(false);
    setDeployError(null);
    setDeployOpen(true);
  };

  const closeDeploy = () => {
    if (deploying) return;
    setDeployOpen(false);
    setDeployError(null);
  };

  const submitDeploy = async (event?: FormEvent) => {
    event?.preventDefault();
    if (deploying || !confirmed || versionInvalid) return;
    setDeploying(true);
    setDeployError(null);
    setActionError(null);
    setNotice(null);
    try {
      const payload: { confirm: true; version?: string } = { confirm: true };
      if (trimmedVersion) payload.version = trimmedVersion;
      const result = await apiPost<ReleaseActionResponse>(
        '/api/v1/releases/deploy',
        payload,
      );
      if (result.outcome === 'success') {
        setNotice(`Deployment succeeded: ${result.detail}`);
      } else {
        setActionError(`Deployment failed: ${result.detail}`);
      }
      setDeployOpen(false);
      setVersion('');
      setConfirmed(false);
      await load();
    } catch (e) {
      const err = e as ApiError;
      if (err.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setDeployError(err.message || 'Deploy request failed');
    } finally {
      setDeploying(false);
    }
  };

  const deployEvents =
    history?.events.filter((event) => event.kind === 'deploy') ?? [];
  const successful = deployEvents.filter((event) => event.outcome === 'success').length;
  const current = history?.current;
  const unavailableReason = actionStatus
    ? actionUnavailableReason(actionStatus, 'deploy')
    : null;

  return (
    <div className="page">
      <PageHeader
        title="Deployment"
        description="Blue-green Task API deployment routing, history, and guarded actions."
        actions={
          <>
            <Button variant="secondary" onClick={() => void load()}>
              Refresh
            </Button>
            {actionStatus?.can_deploy && (
              <Button variant="primary" onClick={openDeploy}>
                Deploy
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

      <Modal
        open={deployOpen}
        title="Deploy new version"
        onClose={closeDeploy}
        footer={
          <>
            <Button variant="ghost" onClick={closeDeploy} disabled={deploying}>
              Cancel
            </Button>
            <Button
              variant="primary"
              onClick={() => void submitDeploy()}
              disabled={deploying || !confirmed || versionInvalid}
            >
              {deploying ? 'Deploying…' : 'Deploy'}
            </Button>
          </>
        }
      >
        <form onSubmit={(event) => void submitDeploy(event)}>
          {deployError && (
            <div className="form-error" role="alert">
              {deployError}
            </div>
          )}
          <p className="muted">
            Build a new API image, start it on the standby port, health-check it,
            then switch Nginx traffic. Failed checks revert automatically.
          </p>
          <div className="mb-3">
            <label htmlFor="deploy-version" className="form-label">
              Image version (optional)
            </label>
            <input
              id="deploy-version"
              className="form-control"
              value={version}
              onChange={(event) => setVersion(event.target.value)}
              maxLength={64}
              pattern="[A-Za-z0-9][A-Za-z0-9._-]*"
              aria-invalid={versionInvalid}
              placeholder="auto (ci-timestamp)"
              autoComplete="off"
              disabled={deploying}
            />
            <p className={`form-hint${versionInvalid ? ' text-danger' : ''}`}>
              {versionInvalid
                ? 'Use letters, digits, dot, dash, or underscore; start with a letter or digit.'
                : 'Letters, digits, dot, dash, or underscore. Leave blank to auto-generate.'}
            </p>
          </div>
          <label className="form-check">
            <input
              type="checkbox"
              checked={confirmed}
              onChange={(event) => setConfirmed(event.target.checked)}
              disabled={deploying}
            />
            I understand this builds and promotes a new API image.
          </label>
        </form>
      </Modal>
    </div>
  );
}
