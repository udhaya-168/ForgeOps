import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { DataTable, type Column } from '../components/ui/DataTable';
import { PageHeader } from '../components/ui/PageHeader';
import {
  Button,
  Card,
  ErrorState,
  Spinner,
  StatusBadge,
} from '../components/ui/primitives';
import { apiGet, apiPost, type ApiError } from '../lib/api';
import { ConfirmDialog } from '../components/ui/Modal';
import { formatBytes, formatDateTime } from '../lib/format';

type BackupRun = {
  id: string;
  created_at: string;
  status: string;
  manifest_present: boolean;
  checksums_present: boolean;
  quiesce: boolean | null;
  git_branch: string | null;
  git_commit: string | null;
  file_count: number;
  size_bytes: number;
  files: string[];
};

type BackupInventory = {
  available: boolean;
  total: number;
  runs: BackupRun[];
};

type ResticSnapshot = {
  id: string;
  short_id: string;
  time: string;
  paths: string[];
  hostname: string | null;
  tags: string[];
};

type ResticStatus = {
  available: boolean;
  repository_configured: boolean;
  password_file_configured: boolean;
  snapshots: ResticSnapshot[];
  error: string | null;
};

type ResticRun = {
  id: number;
  kind: string;
  snapshot_id: string | null;
  target: string | null;
  outcome: string;
  detail: string | null;
  actor: string;
  created_at: string;
};

function quiesceLabel(value: boolean | null): string {
  if (value === true) return 'yes';
  if (value === false) return 'no';
  return 'unknown';
}

function gitLabel(run: BackupRun): string {
  if (!run.git_branch && !run.git_commit) return '—';
  if (run.git_branch && run.git_commit) {
    return `${run.git_branch} @ ${run.git_commit}`;
  }
  return run.git_branch ?? run.git_commit ?? '—';
}

const columns: Column<BackupRun>[] = [
  {
    key: 'run',
    header: 'Backup run',
    render: (run) => (
      <div>
        <code>{run.id}</code>
        <div className="muted small">{formatDateTime(run.created_at)}</div>
      </div>
    ),
  },
  {
    key: 'status',
    header: 'Status',
    render: (run) => (
      <StatusBadge tone={run.status === 'complete' ? 'success' : 'warning'}>
        {run.status}
      </StatusBadge>
    ),
  },
  {
    key: 'quiesce',
    header: 'Quiesced',
    render: (run) => quiesceLabel(run.quiesce),
  },
  {
    key: 'git',
    header: 'Git',
    render: (run) => gitLabel(run),
  },
  {
    key: 'files',
    header: 'Files',
    render: (run) => (
      <div>
        <div>
          {run.file_count} files · {formatBytes(run.size_bytes)}
        </div>
        <div className="muted small">
          {run.files.length > 0 ? run.files.join(', ') : '—'}
        </div>
      </div>
    ),
  },
];

export function BackupPage() {
  const navigate = useNavigate();
  const [inventory, setInventory] = useState<BackupInventory | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [restic, setRestic] = useState<ResticStatus | null>(null);
  const [resticRuns, setResticRuns] = useState<ResticRun[]>([]);
  const [resticNotice, setResticNotice] = useState<{ tone: 'success' | 'error'; text: string } | null>(null);
  const [resticBusy, setResticBusy] = useState(false);
  const [restoreForm, setRestoreForm] = useState({ snapshotId: '', target: 'drill' });
  const [restoreOpen, setRestoreOpen] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiGet<BackupInventory>('/api/v1/backup/runs');
      setInventory(data);
    } catch (e) {
      const err = e as ApiError;
      if (err.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setError(err.message || 'Failed to load backup runs');
    } finally {
      setLoading(false);
    }
  }, [navigate]);

  const loadRestic = useCallback(async () => {
    try {
      setRestic(await apiGet<ResticStatus>('/api/v1/backup/restic/status'));
    } catch {
      setRestic(null);
    }
    try {
      setResticRuns(await apiGet<ResticRun[]>('/api/v1/backup/restic/runs'));
    } catch {
      setResticRuns([]);
    }
  }, []);

  useEffect(() => {
    void load();
    void loadRestic();
  }, [load, loadRestic]);

  const resticAction = async (
    path: string,
    body: Record<string, unknown>,
    successText: string,
  ) => {
    setResticBusy(true);
    setResticNotice(null);
    try {
      const result = await apiPost<{ detail?: string }>(path, body);
      setResticNotice({
        tone: 'success',
        text: result.detail ? `${successText} ${result.detail}` : successText,
      });
      await loadRestic();
    } catch (e) {
      const err = e as ApiError;
      setResticNotice({ tone: 'error', text: err.message || 'Operation failed' });
    } finally {
      setResticBusy(false);
    }
  };

  const planRestore = () =>
    resticAction(
      '/api/v1/backup/restic/restore-plan',
      { snapshot_id: restoreForm.snapshotId, target: restoreForm.target },
      'Restore plan:',
    );

  const latest = inventory?.runs[0] ?? null;
  const runs = inventory?.runs ?? [];

  return (
    <div className="page">
      <PageHeader
        title="Backup & Recovery"
        description="Local backup inventory plus Restic operations. Backups and checks are developer+; restores are administrator-only and confined to the restore root."
        actions={
          <Button variant="secondary" onClick={() => void load()}>
            Refresh
          </Button>
        }
      />

      {loading && !inventory && <Spinner label="Loading backup runs…" />}
      {!loading && error && (
        <ErrorState description={error} onRetry={() => void load()} />
      )}

      {inventory && !error && (
        <>
          <div className="summary-grid">
            <div className="summary-card">
              <span className="summary-label">Backup runs</span>
              <span className="summary-value">
                {inventory.available ? inventory.total : '—'}
              </span>
              <StatusBadge tone={inventory.available ? 'success' : 'warning'}>
                {inventory.available ? 'backup root available' : 'backup root missing'}
              </StatusBadge>
            </div>
            <div className="summary-card">
              <span className="summary-label">Latest run</span>
              <span className="summary-value">{latest ? latest.id : '—'}</span>
              <StatusBadge
                tone={
                  latest
                    ? latest.status === 'complete'
                      ? 'success'
                      : 'warning'
                    : 'neutral'
                }
              >
                {latest ? latest.status : 'no runs'}
              </StatusBadge>
            </div>
            <div className="summary-card">
              <span className="summary-label">Latest size</span>
              <span className="summary-value">
                {latest ? formatBytes(latest.size_bytes) : '—'}
              </span>
              <StatusBadge tone="neutral">
                {latest ? `${latest.file_count} files` : 'no files'}
              </StatusBadge>
            </div>
            <div className="summary-card">
              <span className="summary-label">Latest quiesce</span>
              <span className="summary-value">
                {latest ? quiesceLabel(latest.quiesce) : '—'}
              </span>
              <StatusBadge tone="neutral">service consistency</StatusBadge>
            </div>
          </div>

          <Card
            title="Backup runs"
            subtitle="Source: timestamped directories under backups/ with manifest.txt and SHA256SUMS metadata (read-only)."
          >
            <DataTable
              columns={columns}
              rows={runs}
              rowKey={(run) => run.id}
              loading={loading}
              error={error ?? undefined}
              onRetry={() => void load()}
              emptyTitle={
                inventory.available
                  ? 'No backup runs'
                  : 'Backup directory unavailable'
              }
              emptyDescription={
                inventory.available
                  ? 'No timestamped backup directories were found under backups/.'
                  : 'The configured backup root does not exist on this host.'
              }
            />
              </Card>

          <Card
            title="Restic repository"
            subtitle="External restic binary. Every operation is recorded; a missing tool is reported, never simulated."
            actions={
              <div className="row-actions">
                <Button
                  variant="secondary"
                  onClick={() =>
                    void resticAction('/api/v1/backup/restic/check', {}, 'Repository check:')
                  }
                  disabled={resticBusy}
                >
                  Check repository
                </Button>
                <Button
                  variant="secondary"
                  onClick={() =>
                    void resticAction('/api/v1/backup/restic/backup', {}, 'Backup:')
                  }
                  disabled={resticBusy}
                >
                  Run backup
                </Button>
              </div>
            }
          >
            {resticNotice && (
              <div
                className={resticNotice.tone === 'error' ? 'form-error' : 'notice'}
                role="status"
              >
                {resticNotice.text}
              </div>
            )}

            {restic && (
              <>
                <div className="filter-bar">
                  <StatusBadge tone={restic.available ? 'success' : 'warning'}>
                    {restic.available ? 'restic available' : 'restic not installed'}
                  </StatusBadge>
                  <StatusBadge tone={restic.repository_configured ? 'success' : 'warning'}>
                    {restic.repository_configured
                      ? 'repository configured'
                      : 'repository missing'}
                  </StatusBadge>
                  <StatusBadge tone={restic.password_file_configured ? 'success' : 'warning'}>
                    {restic.password_file_configured
                      ? 'password file configured'
                      : 'password file missing'}
                  </StatusBadge>
                </div>

                {restic.error && <div className="notice">{restic.error}</div>}

                {restic.snapshots.length > 0 && (
                  <div className="table-wrap mb-4">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Snapshot</th>
                          <th>Time</th>
                          <th>Paths</th>
                        </tr>
                      </thead>
                      <tbody>
                        {restic.snapshots.map((snapshot) => (
                          <tr key={snapshot.id}>
                            <td>
                              <code>{snapshot.short_id}</code>
                            </td>
                            <td className="nowrap">{formatDateTime(snapshot.time)}</td>
                            <td>{snapshot.paths.join(', ') || '—'}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                <div className="filter-bar">
                  <div className="filter-field">
                    <label htmlFor="restore-snapshot" className="form-label">
                      Snapshot ID
                    </label>
                    <input
                      id="restore-snapshot"
                      className="form-control"
                      value={restoreForm.snapshotId}
                      placeholder="abc123"
                      onChange={(event) =>
                        setRestoreForm((form) => ({
                          ...form,
                          snapshotId: event.target.value,
                        }))
                      }
                    />
                  </div>
                  <div className="filter-field">
                    <label htmlFor="restore-target" className="form-label">
                      Restore target (inside the restore root)
                    </label>
                    <input
                      id="restore-target"
                      className="form-control"
                      value={restoreForm.target}
                      onChange={(event) =>
                        setRestoreForm((form) => ({
                          ...form,
                          target: event.target.value,
                        }))
                      }
                    />
                  </div>
                </div>

                <div className="form-actions">
                  <Button
                    variant="secondary"
                    onClick={() => void planRestore()}
                    disabled={resticBusy || !restoreForm.snapshotId}
                  >
                    Plan restore
                  </Button>
                  <Button
                    variant="primary"
                    onClick={() => setRestoreOpen(true)}
                    disabled={resticBusy || !restoreForm.snapshotId}
                  >
                    Restore snapshot
                  </Button>
                </div>
              </>
            )}

            {resticRuns.length > 0 && (
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Kind</th>
                      <th>Snapshot</th>
                      <th>Outcome</th>
                      <th>Actor</th>
                      <th>Detail</th>
                    </tr>
                  </thead>
                  <tbody>
                    {resticRuns.map((run) => (
                      <tr key={run.id}>
                        <td>{run.kind}</td>
                        <td>{run.snapshot_id ?? '—'}</td>
                        <td>
                          <StatusBadge
                            tone={run.outcome === 'success' ? 'success' : 'error'}
                          >
                            {run.outcome}
                          </StatusBadge>
                        </td>
                        <td>{run.actor}</td>
                        <td>{run.detail ?? '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </>
      )}

      <ConfirmDialog
        open={restoreOpen}
        title="Restore snapshot"
        message={`Restore ${restoreForm.snapshotId} into ${restoreForm.target}? Existing files in the target may be overwritten.`}
        confirmLabel="Restore"
        destructive
        onConfirm={() => {
          setRestoreOpen(false);
          void resticAction(
            '/api/v1/backup/restic/restore',
            {
              snapshot_id: restoreForm.snapshotId,
              target: restoreForm.target,
              confirm: true,
            },
            'Restore completed.',
          );
        }}
        onCancel={() => setRestoreOpen(false)}
      />
    </div>
  );
}
