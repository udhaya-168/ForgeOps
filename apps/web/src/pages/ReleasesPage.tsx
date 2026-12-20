import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { DataTable, type Column } from '../components/ui/DataTable';
import { PageHeader } from '../components/ui/PageHeader';
import { Button, Card, EmptyState, StatusBadge } from '../components/ui/primitives';
import { Modal } from '../components/ui/Modal';
import { apiGet, apiPost, apiPut, type ApiError } from '../lib/api';
import {
  currentBackendLabel,
  formatReleaseTime,
  formatTransfer,
  type ReleaseEvent,
  type ReleaseHistory,
} from '../lib/releases';

type Evidence = {
  kind: string;
  status: string;
  reference: string | null;
  detail: string | null;
  recorded_by: string;
  recorded_at: string;
};

type Passport = {
  id: number;
  version: string;
  project_id: number | null;
  project_name: string | null;
  commit_sha: string | null;
  image: string | null;
  notes: string;
  created_by: string;
  created_at: string;
  updated_at: string;
  evidence: Evidence[];
  present: number;
  required: number;
  missing: string[];
};

const EVIDENCE_KINDS = [
  'commit',
  'build',
  'tests',
  'security_scan',
  'sbom',
  'image',
  'signature',
  'approval',
  'deployment',
  'health_verification',
];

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

  const [passports, setPassports] = useState<Passport[] | null>(null);
  const [passportError, setPassportError] = useState<string | null>(null);
  const [passportNotice, setPassportNotice] = useState<string | null>(null);
  const [passportBusy, setPassportBusy] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [createForm, setCreateForm] = useState({
    version: '',
    image: '',
    commitSha: '',
    notes: '',
  });
  const [detail, setDetail] = useState<Passport | null>(null);
  const [evidenceForm, setEvidenceForm] = useState({
    kind: 'commit',
    status: 'present',
    reference: '',
    detail: '',
  });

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

  const loadPassports = useCallback(async () => {
    setPassportError(null);
    try {
      setPassports(
        await apiGet<Passport[]>('/api/v1/releases/passports?limit=20'),
      );
    } catch (e) {
      const err = e as ApiError;
      if (err.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setPassportError(err.message || 'Failed to load release passports');
    }
  }, [navigate]);

  useEffect(() => {
    void load();
    void loadPassports();
  }, [load, loadPassports]);

  const createPassport = async (event: FormEvent) => {
    event.preventDefault();
    setPassportBusy(true);
    setPassportNotice(null);
    try {
      const payload: Record<string, unknown> = { version: createForm.version };
      if (createForm.image) payload.image = createForm.image;
      if (createForm.commitSha) payload.commit_sha = createForm.commitSha;
      if (createForm.notes) payload.notes = createForm.notes;
      const created = await apiPost<Passport>('/api/v1/releases/passports', payload);
      setCreateOpen(false);
      setCreateForm({ version: '', image: '', commitSha: '', notes: '' });
      setPassportNotice(`Passport ${created.version} created.`);
      await loadPassports();
    } catch (e) {
      setPassportNotice((e as ApiError).message || 'Failed to create the passport');
    } finally {
      setPassportBusy(false);
    }
  };

  const recordEvidence = async (event: FormEvent) => {
    event.preventDefault();
    if (!detail) return;
    setPassportBusy(true);
    setPassportNotice(null);
    try {
      const updated = await apiPut<Passport>(
        `/api/v1/releases/passports/${detail.id}/evidence/${evidenceForm.kind}`,
        {
          status: evidenceForm.status,
          reference: evidenceForm.reference,
          detail: evidenceForm.detail,
        },
      );
      setDetail(updated);
      setEvidenceForm({ kind: 'commit', status: 'present', reference: '', detail: '' });
      setPassportNotice(`Evidence recorded for ${updated.version}.`);
      await loadPassports();
    } catch (e) {
      setPassportNotice((e as ApiError).message || 'Failed to record evidence');
    } finally {
      setPassportBusy(false);
    }
  };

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

      <Card
        title="Release evidence passports"
        subtitle="Source-to-deployment evidence. Missing items are shown as missing, never inferred."
        actions={
          <Button variant="primary" onClick={() => setCreateOpen(true)}>
            New passport
          </Button>
        }
      >
        {passportNotice && <div className="notice">{passportNotice}</div>}
        {passportError && <div className="form-error">{passportError}</div>}
        {passports && passports.length === 0 && (
          <EmptyState
            title="No release passports"
            description="Create a passport to record release evidence."
          />
        )}
        {passports && passports.length > 0 && (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Version</th>
                  <th>Image</th>
                  <th>Commit</th>
                  <th>Evidence</th>
                  <th>Created by</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {passports.map((passport) => (
                  <tr key={passport.id}>
                    <td>
                      <strong>{passport.version}</strong>
                    </td>
                    <td>{passport.image ? <code>{passport.image}</code> : '—'}</td>
                    <td>
                      {passport.commit_sha ? (
                        <code>{passport.commit_sha.slice(0, 12)}</code>
                      ) : (
                        '—'
                      )}
                    </td>
                    <td>
                      <StatusBadge
                        tone={passport.present === passport.required ? 'success' : 'warning'}
                      >
                        {passport.present}/{passport.required}
                      </StatusBadge>
                    </td>
                    <td>{passport.created_by}</td>
                    <td>
                      <Button variant="ghost" onClick={() => setDetail(passport)}>
                        View
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal
        open={createOpen}
        title="New release passport"
        onClose={() => setCreateOpen(false)}
      >
        <form onSubmit={(event) => void createPassport(event)}>
          <div className="mb-3">
            <label htmlFor="passport-version" className="form-label">
              Version
            </label>
            <input
              id="passport-version"
              className="form-control"
              value={createForm.version}
              onChange={(event) =>
                setCreateForm((form) => ({ ...form, version: event.target.value }))
              }
              required
            />
          </div>
          <div className="mb-3">
            <label htmlFor="passport-image" className="form-label">
              Image (optional)
            </label>
            <input
              id="passport-image"
              className="form-control"
              value={createForm.image}
              placeholder="localhost/forgeops-task-api:0.3.0"
              onChange={(event) =>
                setCreateForm((form) => ({ ...form, image: event.target.value }))
              }
            />
          </div>
          <div className="mb-3">
            <label htmlFor="passport-commit" className="form-label">
              Commit SHA (optional)
            </label>
            <input
              id="passport-commit"
              className="form-control"
              value={createForm.commitSha}
              onChange={(event) =>
                setCreateForm((form) => ({ ...form, commitSha: event.target.value }))
              }
            />
          </div>
          <div className="mb-3">
            <label htmlFor="passport-notes" className="form-label">
              Notes (optional)
            </label>
            <input
              id="passport-notes"
              className="form-control"
              value={createForm.notes}
              onChange={(event) =>
                setCreateForm((form) => ({ ...form, notes: event.target.value }))
              }
            />
          </div>
          <div className="form-actions">
            <Button type="button" variant="ghost" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" disabled={passportBusy}>
              Create passport
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={detail !== null}
        title={`Passport ${detail?.version ?? ''}`}
        onClose={() => setDetail(null)}
      >
        {detail && (
          <>
            <p className="muted small">
              {detail.image ?? 'no image'} · {detail.commit_sha ?? 'no commit'} ·{' '}
              {detail.present}/{detail.required} evidence recorded
            </p>
            {detail.missing.length > 0 && (
              <div className="notice mb-4">Missing: {detail.missing.join(', ')}</div>
            )}
            <div className="table-wrap mb-4">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Evidence</th>
                    <th>Status</th>
                    <th>Reference</th>
                    <th>Recorded by</th>
                  </tr>
                </thead>
                <tbody>
                  {detail.evidence.map((entry) => (
                    <tr key={entry.kind}>
                      <td>{entry.kind}</td>
                      <td>
                        <StatusBadge
                          tone={
                            entry.status === 'present'
                              ? 'success'
                              : entry.status === 'failed'
                                ? 'error'
                                : 'warning'
                          }
                        >
                          {entry.status}
                        </StatusBadge>
                      </td>
                      <td>{entry.reference ?? '—'}</td>
                      <td>{entry.recorded_by}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <form onSubmit={(event) => void recordEvidence(event)}>
              <div className="filter-bar">
                <div className="filter-field">
                  <label htmlFor="evidence-kind" className="form-label">
                    Evidence kind
                  </label>
                  <select
                    id="evidence-kind"
                    className="form-control"
                    value={evidenceForm.kind}
                    onChange={(event) =>
                      setEvidenceForm((form) => ({ ...form, kind: event.target.value }))
                    }
                  >
                    {EVIDENCE_KINDS.map((kind) => (
                      <option key={kind} value={kind}>
                        {kind}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="filter-field">
                  <label htmlFor="evidence-status" className="form-label">
                    Status
                  </label>
                  <select
                    id="evidence-status"
                    className="form-control"
                    value={evidenceForm.status}
                    onChange={(event) =>
                      setEvidenceForm((form) => ({ ...form, status: event.target.value }))
                    }
                  >
                    <option value="present">present</option>
                    <option value="failed">failed</option>
                    <option value="missing">missing</option>
                  </select>
                </div>
              </div>
              <div className="mb-3">
                <label htmlFor="evidence-reference" className="form-label">
                  Reference
                </label>
                <input
                  id="evidence-reference"
                  className="form-control"
                  value={evidenceForm.reference}
                  placeholder="build number, report path, digest"
                  onChange={(event) =>
                    setEvidenceForm((form) => ({ ...form, reference: event.target.value }))
                  }
                />
              </div>
              <div className="mb-3">
                <label htmlFor="evidence-detail" className="form-label">
                  Detail
                </label>
                <input
                  id="evidence-detail"
                  className="form-control"
                  value={evidenceForm.detail}
                  onChange={(event) =>
                    setEvidenceForm((form) => ({ ...form, detail: event.target.value }))
                  }
                />
              </div>
              <div className="form-actions">
                <Button type="submit" variant="primary" disabled={passportBusy}>
                  Record evidence
                </Button>
              </div>
            </form>
          </>
        )}
      </Modal>
    </div>
  );
}
