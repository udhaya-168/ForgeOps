import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { ConfirmDialog, Modal } from '../components/ui/Modal';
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
  description: string;
  repository_url: string;
  default_branch: string;
  environment: string;
  owner: string;
  build_config: string;
  deploy_config: string;
  is_archived: boolean;
  health: string;
  created_at: string;
  updated_at: string;
};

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

type ProjectForm = {
  name: string;
  slug: string;
  description: string;
  repository_url: string;
  default_branch: string;
  environment: string;
  owner: string;
  build_config: string;
  deploy_config: string;
};

const EMPTY_FORM: ProjectForm = {
  name: '',
  slug: '',
  description: '',
  repository_url: '',
  default_branch: 'main',
  environment: 'local',
  owner: '',
  build_config: '',
  deploy_config: '',
};

function formatDate(value: string): string {
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString();
}

function healthTone(health: string): 'success' | 'warning' | 'neutral' {
  if (health === 'configured') return 'success';
  if (health === 'unconfigured') return 'warning';
  return 'neutral';
}

export function ProjectsPage() {
  const navigate = useNavigate();
  const [projects, setProjects] = useState<Project[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [includeArchived, setIncludeArchived] = useState(false);

  const [modal, setModal] = useState<'create' | 'edit' | null>(null);
  const [editing, setEditing] = useState<Project | null>(null);
  const [form, setForm] = useState<ProjectForm>(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [archiveTarget, setArchiveTarget] = useState<Project | null>(null);
  const [historyTarget, setHistoryTarget] = useState<Project | null>(null);
  const [history, setHistory] = useState<AuditEvent[] | null>(null);
  const [historyError, setHistoryError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const query = includeArchived ? '?include_archived=true' : '';
      const data = await apiGet<Project[]>(`/api/v1/projects${query}`);
      setProjects(data);
    } catch (e) {
      const err = e as ApiError;
      if (err.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setError(err.message || 'Failed to load projects');
    } finally {
      setLoading(false);
    }
  }, [includeArchived, navigate]);

  useEffect(() => {
    void load();
  }, [load]);

  const openCreate = () => {
    setEditing(null);
    setForm(EMPTY_FORM);
    setFormError(null);
    setModal('create');
  };

  const openEdit = (project: Project) => {
    setEditing(project);
    setForm({
      name: project.name,
      slug: project.slug,
      description: project.description,
      repository_url: project.repository_url,
      default_branch: project.default_branch,
      environment: project.environment,
      owner: project.owner,
      build_config: project.build_config,
      deploy_config: project.deploy_config,
    });
    setFormError(null);
    setModal('edit');
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setFormError(null);
    setNotice(null);
    try {
      if (editing) {
        await apiPatch<Project>(`/api/v1/projects/${editing.id}`, {
          name: form.name,
          description: form.description,
          repository_url: form.repository_url,
          default_branch: form.default_branch,
          environment: form.environment,
          owner: form.owner,
          build_config: form.build_config,
          deploy_config: form.deploy_config,
        });
        setNotice(`Project ${form.name} updated.`);
      } else {
        const payload: Record<string, unknown> = {
          name: form.name,
          description: form.description,
          repository_url: form.repository_url,
          default_branch: form.default_branch,
          environment: form.environment,
          owner: form.owner,
          build_config: form.build_config,
          deploy_config: form.deploy_config,
        };
        if (form.slug) payload.slug = form.slug;
        await apiPost<Project>('/api/v1/projects', payload);
        setNotice(`Project ${form.name} registered.`);
      }
      setModal(null);
      setEditing(null);
      await load();
    } catch (e) {
      const err = e as ApiError;
      setFormError(err.message || 'Failed to save the project');
    } finally {
      setSaving(false);
    }
  };

  const setArchived = async () => {
    if (!archiveTarget) return;
    const target = archiveTarget;
    setArchiveTarget(null);
    setNotice(null);
    try {
      await apiPatch<Project>(`/api/v1/projects/${target.id}`, {
        is_archived: !target.is_archived,
      });
      setNotice(
        target.is_archived
          ? `Project ${target.name} restored.`
          : `Project ${target.name} archived.`,
      );
      await load();
    } catch (e) {
      const err = e as ApiError;
      setError(err.message || 'Failed to update the project');
    }
  };

  const openHistory = async (project: Project) => {
    setHistoryTarget(project);
    setHistory(null);
    setHistoryError(null);
    try {
      const events = await apiGet<AuditEvent[]>(
        `/api/v1/projects/${project.id}/history?limit=20`,
      );
      setHistory(events);
    } catch (e) {
      const err = e as ApiError;
      setHistoryError(err.message || 'Failed to load project history');
    }
  };

  return (
    <div className="page">
      <PageHeader
        title="Projects"
        description="Registered software projects, their environments and configuration. Health reflects configuration state, not unmeasured runtime state."
        actions={
          <>
            <Button variant="secondary" onClick={() => void load()}>
              Refresh
            </Button>
            <Button variant="primary" onClick={openCreate}>
              Register project
            </Button>
          </>
        }
      />

      {notice && <div className="notice">{notice}</div>}

      <Card
        title="Project registry"
        subtitle="Every project has a unique slug identity. Archived projects are hidden unless requested."
        actions={
          <label className="form-check">
            <input
              type="checkbox"
              checked={includeArchived}
              onChange={(event) => setIncludeArchived(event.target.checked)}
            />
            Show archived
          </label>
        }
      >
        {loading && <Spinner label="Loading projects…" />}
        {!loading && error && (
          <ErrorState description={error} onRetry={() => void load()} />
        )}
        {!loading && !error && projects && projects.length === 0 && (
          <EmptyState
            title="No projects yet"
            description="Register the first project to start managing its lifecycle."
          />
        )}
        {!loading && !error && projects && projects.length > 0 && (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Project</th>
                  <th>Slug</th>
                  <th>Environment</th>
                  <th>Owner</th>
                  <th>Health</th>
                  <th>Updated</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {projects.map((project) => (
                  <tr key={project.id}>
                    <td>
                      <strong>{project.name}</strong>
                      {project.description && (
                        <p className="muted small">{project.description}</p>
                      )}
                    </td>
                    <td>
                      <code>{project.slug}</code>
                    </td>
                    <td>{project.environment}</td>
                    <td>{project.owner || '—'}</td>
                    <td>
                      <StatusBadge tone={healthTone(project.health)}>
                        {project.health}
                      </StatusBadge>
                      {project.is_archived && (
                        <StatusBadge tone="neutral">archived</StatusBadge>
                      )}
                    </td>
                    <td className="nowrap">{formatDate(project.updated_at)}</td>
                    <td>
                      <div className="row-actions">
                        <Button
                          variant="ghost"
                          onClick={() => void openHistory(project)}
                        >
                          History
                        </Button>
                        <Button variant="ghost" onClick={() => openEdit(project)}>
                          Edit
                        </Button>
                        <Button
                          variant="ghost"
                          onClick={() => setArchiveTarget(project)}
                        >
                          {project.is_archived ? 'Restore' : 'Archive'}
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal
        open={modal !== null}
        title={editing ? `Edit ${editing.name}` : 'Register project'}
        onClose={() => {
          setModal(null);
          setEditing(null);
        }}
      >
        <form onSubmit={(event) => void submit(event)}>
          <div className="filter-bar">
            <div className="filter-field">
              <label htmlFor="project-name" className="form-label">
                Name
              </label>
              <input
                id="project-name"
                className="form-control"
                value={form.name}
                onChange={(event) =>
                  setForm((value) => ({ ...value, name: event.target.value }))
                }
                required
              />
            </div>
            <div className="filter-field">
              <label htmlFor="project-slug" className="form-label">
                Slug {editing ? '(fixed)' : '(optional)'}
              </label>
              <input
                id="project-slug"
                className="form-control"
                value={form.slug}
                disabled={Boolean(editing)}
                placeholder="generated from the name"
                onChange={(event) =>
                  setForm((value) => ({ ...value, slug: event.target.value }))
                }
              />
            </div>
          </div>

          <div className="mb-3">
            <label htmlFor="project-description" className="form-label">
              Description
            </label>
            <input
              id="project-description"
              className="form-control"
              value={form.description}
              onChange={(event) =>
                setForm((value) => ({ ...value, description: event.target.value }))
              }
            />
          </div>

          <div className="mb-3">
            <label htmlFor="project-repository" className="form-label">
              Repository URL
            </label>
            <input
              id="project-repository"
              className="form-control"
              value={form.repository_url}
              placeholder="http://127.0.0.1:3001/forgeopsadmin/ForgeOps.git"
              onChange={(event) =>
                setForm((value) => ({ ...value, repository_url: event.target.value }))
              }
            />
          </div>

          <div className="filter-bar">
            <div className="filter-field">
              <label htmlFor="project-branch" className="form-label">
                Default branch
              </label>
              <input
                id="project-branch"
                className="form-control"
                value={form.default_branch}
                onChange={(event) =>
                  setForm((value) => ({ ...value, default_branch: event.target.value }))
                }
              />
            </div>
            <div className="filter-field">
              <label htmlFor="project-environment" className="form-label">
                Environment
              </label>
              <input
                id="project-environment"
                className="form-control"
                value={form.environment}
                onChange={(event) =>
                  setForm((value) => ({ ...value, environment: event.target.value }))
                }
              />
            </div>
            <div className="filter-field">
              <label htmlFor="project-owner" className="form-label">
                Owner
              </label>
              <input
                id="project-owner"
                className="form-control"
                value={form.owner}
                onChange={(event) =>
                  setForm((value) => ({ ...value, owner: event.target.value }))
                }
              />
            </div>
          </div>

          <div className="mb-3">
            <label htmlFor="project-build" className="form-label">
              Build configuration
            </label>
            <input
              id="project-build"
              className="form-control"
              value={form.build_config}
              placeholder="command or pipeline reference"
              onChange={(event) =>
                setForm((value) => ({ ...value, build_config: event.target.value }))
              }
            />
          </div>

          <div className="mb-3">
            <label htmlFor="project-deploy" className="form-label">
              Deployment configuration
            </label>
            <input
              id="project-deploy"
              className="form-control"
              value={form.deploy_config}
              placeholder="script or environment reference"
              onChange={(event) =>
                setForm((value) => ({ ...value, deploy_config: event.target.value }))
              }
            />
          </div>

          {formError && (
            <div className="form-error" role="alert">
              {formError}
            </div>
          )}

          <div className="form-actions">
            <Button
              type="button"
              variant="ghost"
              onClick={() => {
                setModal(null);
                setEditing(null);
              }}
            >
              Cancel
            </Button>
            <Button type="submit" variant="primary" disabled={saving}>
              {saving ? 'Saving…' : editing ? 'Save changes' : 'Register project'}
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={historyTarget !== null}
        title={`History: ${historyTarget?.name ?? ''}`}
        onClose={() => setHistoryTarget(null)}
      >
        {historyError && <div className="form-error">{historyError}</div>}
        {!historyError && history === null && <Spinner label="Loading history…" />}
        {history && history.length === 0 && (
          <EmptyState title="No recorded activity" description="Changes to this project will appear here." />
        )}
        {history && history.length > 0 && (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Time</th>
                  <th>Actor</th>
                  <th>Action</th>
                  <th>Detail</th>
                </tr>
              </thead>
              <tbody>
                {history.map((event) => (
                  <tr key={event.id}>
                    <td className="nowrap">{formatDate(event.created_at)}</td>
                    <td>{event.actor}</td>
                    <td>
                      <code>{event.action}</code>
                    </td>
                    <td>{event.detail || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={archiveTarget !== null}
        title={archiveTarget?.is_archived ? 'Restore project' : 'Archive project'}
        message={
          archiveTarget?.is_archived
            ? `Restore ${archiveTarget?.name} to the active registry?`
            : `Archive ${archiveTarget?.name}? It stays in the database and can be restored later.`
        }
        confirmLabel={archiveTarget?.is_archived ? 'Restore' : 'Archive'}
        destructive={!archiveTarget?.is_archived}
        onConfirm={() => void setArchived()}
        onCancel={() => setArchiveTarget(null)}
      />
    </div>
  );
}
