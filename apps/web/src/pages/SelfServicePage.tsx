import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { ConfirmDialog } from '../components/ui/Modal';
import { PageHeader } from '../components/ui/PageHeader';
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  Spinner,
  StatusBadge,
} from '../components/ui/primitives';
import { apiGet, apiPatch, apiPost, type ApiError } from '../lib/api';

type Project = {
  id: number;
  name: string;
  slug: string;
  environment: string;
  owner: string;
  health: string;
};

type ReleaseEvent = {
  timestamp: string;
  kind: string;
  outcome: string;
  image: string | null;
  detail: string | null;
};

type DeploymentRequest = {
  id: number;
  project_id: number;
  project_name: string;
  project_slug: string;
  requested_by: string;
  version: string | null;
  status: 'pending' | 'approved' | 'rejected' | 'deployed' | 'cancelled';
  created_at: string;
  updated_at: string;
  decided_by: string | null;
  decision_note: string | null;
};

type ResourceAssessment = {
  level: 'ok' | 'warning' | 'blocked';
  reasons: string[];
  metrics: {
    cpu_count: number;
    load_1: number;
    memory_percent: number;
    disk_percent: number;
  };
  can_schedule: boolean;
};

type Summary = {
  user: { username: string; role: string };
  capabilities: { can_request_deployment: boolean; can_decide_deployment: boolean };
  projects: Project[];
  environments: string[];
  release: {
    current: {
      available: boolean;
      serving_upstream: string | null;
      serving_port: number | null;
      standby_upstream: string | null;
      standby_port: number | null;
    };
    recent: ReleaseEvent[];
  };
  pipelines: {
    available: boolean;
    jobs: Array<{
      name: string;
      color: string;
      last_build: { number: number | null; result: string | null; building: boolean | null } | null;
    }>;
  };
  deployment_requests: DeploymentRequest[];
  documentation: Array<{ title: string; path: string }>;
};

function requestTone(status: DeploymentRequest['status']) {
  if (status === 'approved' || status === 'deployed') return 'success' as const;
  if (status === 'rejected' || status === 'cancelled') return 'error' as const;
  return 'warning' as const;
}

function jobTone(color: string) {
  if (color.startsWith('blue')) return 'success' as const;
  if (color.startsWith('red')) return 'error' as const;
  if (color.startsWith('yellow')) return 'warning' as const;
  return 'neutral' as const;
}

function formatDate(value: string): string {
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString();
}

export function SelfServicePage() {
  const navigate = useNavigate();
  const [summary, setSummary] = useState<Summary | null>(null);
  const [resources, setResources] = useState<ResourceAssessment | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [projectId, setProjectId] = useState('');
  const [version, setVersion] = useState('');
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ tone: 'success' | 'error'; text: string } | null>(null);
  const [decision, setDecision] = useState<{
    request: DeploymentRequest;
    status: 'approved' | 'rejected';
  } | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiGet<Summary>('/api/v1/self-service');
      setSummary(data);
      setProjectId((current) => current || String(data.projects[0]?.id ?? ''));
    } catch (e) {
      const err = e as ApiError;
      if (err.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setError(err.message || 'Failed to load the self-service portal');
    } finally {
      setLoading(false);
    }
  }, [navigate]);

  const loadResources = useCallback(async () => {
    try {
      setResources(
        await apiGet<ResourceAssessment>('/api/v1/intelligence/resources'),
      );
    } catch {
      setResources(null);
    }
  }, []);

  useEffect(() => {
    void load();
    void loadResources();
  }, [load, loadResources]);

  const submitRequest = async (event: FormEvent) => {
    event.preventDefault();
    if (!projectId) return;
    setBusy(true);
    setNotice(null);
    try {
      const payload: Record<string, unknown> = { project_id: Number(projectId) };
      if (version.trim()) payload.version = version.trim();
      await apiPost<DeploymentRequest>('/api/v1/self-service/deployment-requests', payload);
      setVersion('');
      setNotice({ tone: 'success', text: 'Deployment request submitted for approval.' });
      await load();
    } catch (e) {
      const err = e as ApiError;
      setNotice({ tone: 'error', text: err.message || 'Failed to submit the request' });
    } finally {
      setBusy(false);
    }
  };

  const decide = async () => {
    if (!decision) return;
    const { request, status } = decision;
    setDecision(null);
    setBusy(true);
    setNotice(null);
    try {
      await apiPatch<DeploymentRequest>(
        `/api/v1/self-service/deployment-requests/${request.id}`,
        { status },
      );
      setNotice({ tone: 'success', text: `Request ${request.id} ${status}.` });
      await load();
    } catch (e) {
      const err = e as ApiError;
      setNotice({ tone: 'error', text: err.message || 'Failed to record the decision' });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="page">
      <PageHeader
        title="Self-Service Portal"
        description="Your projects, pipeline status, release routing and deployment requests. Approval records intent; execution stays with the guarded release actions."
        actions={
          <Button variant="secondary" onClick={() => void load()}>
            Refresh
          </Button>
        }
      />

      {loading && !summary && <Spinner label="Loading self-service portal…" />}
      {!loading && error && (
        <ErrorState description={error} onRetry={() => void load()} />
      )}

      {summary && !error && (
        <>
          {notice && (
            <div
              className={notice.tone === 'error' ? 'form-error' : 'notice'}
              role="status"
            >
              {notice.text}
            </div>
          )}

          <div className="summary-grid">
            <div className="summary-card">
              <span className="summary-label">Signed in as</span>
              <span className="summary-value">{summary.user.username}</span>
              <StatusBadge tone="info">{summary.user.role}</StatusBadge>
            </div>
            <div className="summary-card">
              <span className="summary-label">Projects</span>
              <span className="summary-value">{summary.projects.length}</span>
              <StatusBadge tone="neutral">registered</StatusBadge>
            </div>
            <div className="summary-card">
              <span className="summary-label">Environments</span>
              <span className="summary-value">
                {summary.environments.join(', ') || 'none'}
              </span>
              <StatusBadge tone="neutral">from projects</StatusBadge>
            </div>
            <div className="summary-card">
              <span className="summary-label">Serving upstream</span>
              <span className="summary-value">
                {summary.release.current.serving_upstream ?? 'unknown'}
              </span>
              <StatusBadge tone="info">
                {summary.release.current.serving_port
                  ? `port ${summary.release.current.serving_port}`
                  : 'routing unavailable'}
              </StatusBadge>
            </div>
          </div>

          <div className="dashboard-grid">
            <Card
              title="Request a deployment"
              subtitle="Requests are recorded and approved by an administrator. They do not deploy by themselves."
            >
              {summary.capabilities.can_request_deployment ? (
                <form onSubmit={(event) => void submitRequest(event)}>
                  <div className="mb-3">
                    <label htmlFor="request-project" className="form-label">
                      Project
                    </label>
                    <select
                      id="request-project"
                      className="form-control"
                      value={projectId}
                      onChange={(event) => setProjectId(event.target.value)}
                      required
                    >
                      {summary.projects.length === 0 && (
                        <option value="">No projects registered</option>
                      )}
                      {summary.projects.map((project) => (
                        <option key={project.id} value={project.id}>
                          {project.name} ({project.environment})
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="mb-3">
                    <label htmlFor="request-version" className="form-label">
                      Image version (optional)
                    </label>
                    <input
                      id="request-version"
                      className="form-control"
                      value={version}
                      placeholder="ci-9"
                      onChange={(event) => setVersion(event.target.value)}
                    />
                  </div>
                  <div className="form-actions">
                    <Button
                      type="submit"
                      variant="primary"
                      disabled={
                        busy ||
                        !projectId ||
                        resources?.can_schedule === false
                      }
                    >
                      Submit request
                    </Button>
                  </div>
                </form>
              ) : (
                <div className="notice">
                  Your role can view the portal but cannot request deployments.
                </div>
              )}
            </Card>

            <Card
              title="Resource readiness"
              subtitle="Measured host capacity before scheduling more work."
            >
              {resources === null ? (
                <EmptyState
                  title="No resource data"
                  description="The platform API did not return a resource assessment."
                />
              ) : (
                <>
                  <div className="filter-bar">
                    <StatusBadge
                      tone={
                        resources.level === 'ok'
                          ? 'success'
                          : resources.level === 'warning'
                            ? 'warning'
                            : 'error'
                      }
                    >
                      {resources.level}
                    </StatusBadge>
                    <span className="muted small">
                      {resources.can_schedule ? 'Scheduling allowed' : 'Scheduling blocked'}
                    </span>
                  </div>
                  {(resources.reasons?.length ?? 0) > 0 && (
                    <ul className="service-list">
                      {resources.reasons?.map((reason) => (
                        <li key={reason}>{reason}</li>
                      ))}
                    </ul>
                  )}
                  <p className="muted small">
                    Load {resources.metrics?.load_1 ?? '—'} · Memory{' '}
                    {resources.metrics?.memory_percent ?? '—'}% · Disk{' '}
                    {resources.metrics?.disk_percent ?? '—'}% ·{' '}
                    {resources.metrics?.cpu_count ?? '—'} cores
                  </p>
                </>
              )}
            </Card>

            <Card
              title="My projects"
              subtitle="Registered projects visible to your account with configuration health."
            >
              {summary.projects.length === 0 ? (
                <EmptyState
                  title="No projects"
                  description="Register a project to manage it here."
                />
              ) : (
                <ul className="service-list">
                  {summary.projects.map((project) => (
                    <li key={project.id}>
                      <span>
                        {project.name}{' '}
                        <span className="muted small">({project.environment})</span>
                      </span>
                      <StatusBadge
                        tone={project.health === 'configured' ? 'success' : 'warning'}
                      >
                        {project.health}
                      </StatusBadge>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card
              title="Deployment requests"
              subtitle="Newest first. Only administrators can approve or reject pending requests."
            >
              {summary.deployment_requests.length === 0 ? (
                <EmptyState
                  title="No deployment requests"
                  description="Requests you create appear here with their approval status."
                />
              ) : (
                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>ID</th>
                        <th>Project</th>
                        <th>Version</th>
                        <th>Status</th>
                        <th>Requested by</th>
                        <th>Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {summary.deployment_requests.map((request) => (
                        <tr key={request.id}>
                          <td>{request.id}</td>
                          <td>{request.project_name}</td>
                          <td>{request.version ?? 'current'}</td>
                          <td>
                            <StatusBadge tone={requestTone(request.status)}>
                              {request.status}
                            </StatusBadge>
                          </td>
                          <td>{request.requested_by}</td>
                          <td>
                            {summary.capabilities.can_decide_deployment &&
                            request.status === 'pending' ? (
                              <div className="row-actions">
                                <Button
                                  variant="ghost"
                                  onClick={() =>
                                    setDecision({ request, status: 'approved' })
                                  }
                                >
                                  Approve
                                </Button>
                                <Button
                                  variant="ghost"
                                  onClick={() =>
                                    setDecision({ request, status: 'rejected' })
                                  }
                                >
                                  Reject
                                </Button>
                              </div>
                            ) : (
                              request.decided_by ?? '—'
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>

            <Card title="Recent releases" subtitle="Latest blue-green events from the release log.">
              {summary.release.recent.length === 0 ? (
                <EmptyState
                  title="No release events"
                  description="Deploy and rollback events will appear here."
                />
              ) : (
                <ul className="service-list">
                  {summary.release.recent.map((event, index) => (
                    <li key={`${event.timestamp}-${index}`}>
                      <span>
                        <StatusBadge
                          tone={event.outcome === 'success' ? 'success' : 'error'}
                        >
                          {event.kind}
                        </StatusBadge>{' '}
                        {event.image ?? event.detail ?? 'release event'}
                      </span>
                      <span className="muted small">{formatDate(event.timestamp)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card title="Pipeline status" subtitle="Jenkins jobs and their last result.">
              {!summary.pipelines.available ? (
                <div className="notice">Jenkins is not reachable right now.</div>
              ) : summary.pipelines.jobs.length === 0 ? (
                <EmptyState
                  title="No pipeline jobs"
                  description="Create a Jenkins job to see it here."
                />
              ) : (
                <ul className="service-list">
                  {summary.pipelines.jobs.map((job) => (
                    <li key={job.name}>
                      <span>{job.name}</span>
                      <StatusBadge tone={jobTone(job.color)}>
                        {job.last_build?.result ?? job.color ?? 'unknown'}
                      </StatusBadge>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card title="Documentation" subtitle="Verified platform guides in the repository.">
              <ul className="service-list">
                {summary.documentation.map((entry) => (
                  <li key={entry.path}>
                    <span>{entry.title}</span>
                    <code>{entry.path}</code>
                  </li>
                ))}
              </ul>
            </Card>
          </div>
        </>
      )}

      <ConfirmDialog
        open={decision !== null}
        title={decision?.status === 'approved' ? 'Approve request' : 'Reject request'}
        message={`${decision?.status === 'approved' ? 'Approve' : 'Reject'} deployment request ${decision?.request.id} for ${decision?.request.project_name}? This records the decision; it does not deploy.`}
        confirmLabel={decision?.status === 'approved' ? 'Approve' : 'Reject'}
        destructive={decision?.status === 'rejected'}
        onConfirm={() => void decide()}
        onCancel={() => setDecision(null)}
      />
    </div>
  );
}
