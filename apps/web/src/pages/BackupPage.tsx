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
import { apiGet, type ApiError } from '../lib/api';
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

  useEffect(() => {
    void load();
  }, [load]);

  const latest = inventory?.runs[0] ?? null;
  const runs = inventory?.runs ?? [];

  return (
    <div className="page">
      <PageHeader
        title="Backup & Recovery"
        description="Read-only inventory of local backup runs. Creating backups and restoring remain manual scripts."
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
        </>
      )}
    </div>
  );
}
