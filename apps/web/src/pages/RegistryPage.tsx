import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { DataTable, type Column } from '../components/ui/DataTable';
import { PageHeader } from '../components/ui/PageHeader';
import { Button, Card, EmptyState, StatusBadge } from '../components/ui/primitives';
import { apiGet, apiPost, type ApiError } from '../lib/api';

type RegistryImage = {
  id: string;
  tags: string[];
  created: number | null;
  size_bytes: number;
  containers: number;
  in_use: boolean;
};

type Manifest = {
  repository: string;
  tag: string;
  digest: string | null;
  media_type: string;
  size_bytes: number;
  layers: number;
  layer_bytes: number;
  created: string | null;
};

type CleanupProposal = {
  repository: string;
  tag: string;
  digest: string | null;
  size_bytes: number;
  created: string | null;
  newer_tag: string;
  reason: string;
};

type CleanupResponse = {
  proposed: CleanupProposal[];
  scanned_repositories: number;
  images_available: boolean;
  note: string;
};

function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 B';
  const units = ['B', 'KiB', 'MiB', 'GiB', 'TiB'];
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value.toFixed(unit === 0 ? 0 : 1)} ${units[unit]}`;
}

function formatCreated(value: number | null): string {
  if (value === null) return '—';
  const parsed = new Date(value * 1000);
  return Number.isNaN(parsed.getTime()) ? '—' : parsed.toLocaleString();
}

const columns: Column<RegistryImage>[] = [
  {
    key: 'tags',
    header: 'Image',
    render: (image) =>
      image.tags.length > 0 ? (
        <>
          {image.tags.map((tag) => (
            <div key={tag}>
              <code>{tag}</code>
            </div>
          ))}
        </>
      ) : (
        <span className="muted">&lt;none&gt;</span>
      ),
  },
  {
    key: 'id',
    header: 'ID',
    render: (image) => <code>{image.id}</code>,
  },
  {
    key: 'created',
    header: 'Created',
    render: (image) => formatCreated(image.created),
  },
  {
    key: 'size',
    header: 'Size',
    render: (image) => formatBytes(image.size_bytes),
  },
  {
    key: 'usage',
    header: 'Usage',
    render: (image) => (
      <StatusBadge tone={image.in_use ? 'success' : 'neutral'}>
        {image.in_use ? `in use (${image.containers})` : 'unused'}
      </StatusBadge>
    ),
  },
];

export function RegistryPage() {
  const navigate = useNavigate();
  const [images, setImages] = useState<RegistryImage[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [repositories, setRepositories] = useState<string[] | null>(null);
  const [registryError, setRegistryError] = useState<string | null>(null);
  const [selectedRepo, setSelectedRepo] = useState('');
  const [tags, setTags] = useState<string[]>([]);
  const [selectedTag, setSelectedTag] = useState('');
  const [manifest, setManifest] = useState<Manifest | null>(null);
  const [targetRepo, setTargetRepo] = useState('');
  const [targetTag, setTargetTag] = useState('');
  const [overwrite, setOverwrite] = useState(false);
  const [registryBusy, setRegistryBusy] = useState(false);
  const [registryNotice, setRegistryNotice] = useState<{ tone: 'success' | 'error'; text: string } | null>(null);
  const [cleanup, setCleanup] = useState<CleanupResponse | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiGet<RegistryImage[]>('/api/v1/registry/images');
      setImages(data);
    } catch (e) {
      const err = e as ApiError;
      if (err.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setError(err.message || 'Failed to load local images');
    } finally {
      setLoading(false);
    }
  }, [navigate]);

  const loadRegistry = useCallback(async () => {
    setRegistryError(null);
    try {
      setRepositories(await apiGet<string[]>('/api/v1/registry/repositories'));
    } catch (e) {
      const err = e as ApiError;
      if (err.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setRegistryError(err.message || 'Failed to load registry repositories');
    }
  }, [navigate]);

  const loadCleanup = useCallback(async () => {
    try {
      setCleanup(
        await apiGet<CleanupResponse>('/api/v1/registry/cleanup-proposals'),
      );
    } catch {
      setCleanup(null);
    }
  }, []);

  useEffect(() => {
    void load();
    void loadRegistry();
    void loadCleanup();
  }, [load, loadRegistry, loadCleanup]);

  useEffect(() => {
    if (!selectedRepo) {
      setTags([]);
      setSelectedTag('');
      return;
    }
    let active = true;
    apiGet<{ repository: string; tags: string[] }>(
      `/api/v1/registry/repositories/${selectedRepo}/tags`,
    )
      .then((data) => {
        if (!active) return;
        setTags(data.tags);
        setSelectedTag(data.tags[0] ?? '');
      })
      .catch((e: ApiError) => {
        if (active) setRegistryError(e.message);
      });
    return () => {
      active = false;
    };
  }, [selectedRepo]);

  useEffect(() => {
    if (!selectedRepo || !selectedTag) {
      setManifest(null);
      return;
    }
    let active = true;
    apiGet<Manifest>(
      `/api/v1/registry/repositories/${selectedRepo}/tags/${selectedTag}`,
    )
      .then((data) => {
        if (active) setManifest(data);
      })
      .catch(() => {
        if (active) setManifest(null);
      });
    return () => {
      active = false;
    };
  }, [selectedRepo, selectedTag]);

  const promote = async (event: FormEvent) => {
    event.preventDefault();
    if (!selectedRepo || !selectedTag) return;
    setRegistryBusy(true);
    setRegistryNotice(null);
    try {
      const result = await apiPost<{ source: string; target: string; digest: string | null }>(
        '/api/v1/registry/promotions',
        {
          source_repository: selectedRepo,
          source_tag: selectedTag,
          target_repository: targetRepo,
          target_tag: targetTag,
          overwrite,
        },
      );
      setRegistryNotice({
        tone: 'success',
        text: `Promoted ${result.source} to ${result.target}.`,
      });
      setOverwrite(false);
      await loadCleanup();
    } catch (e) {
      const err = e as ApiError;
      setRegistryNotice({ tone: 'error', text: err.message || 'Promotion failed' });
    } finally {
      setRegistryBusy(false);
    }
  };

  const inUse = images?.filter((image) => image.in_use).length ?? 0;
  const totalBytes = images?.reduce((total, image) => total + image.size_bytes, 0) ?? 0;

  return (
    <div className="page">
      <PageHeader
        title="Registry"
        description="Local container image inventory on the rootless Podman engine plus the self-hosted OCI registry. Reads are open to viewers; promotion is developer+ and audited."
        actions={
          <Button variant="secondary" onClick={() => void load()}>
            Refresh
          </Button>
        }
      />

      <div className="summary-grid">
        <div className="summary-card">
          <span className="summary-label">Images</span>
          <span className="summary-value">{images ? images.length : '—'}</span>
          <StatusBadge tone="neutral">local inventory</StatusBadge>
        </div>
        <div className="summary-card">
          <span className="summary-label">In use</span>
          <span className="summary-value">{images ? inUse : '—'}</span>
          <StatusBadge tone={images && inUse > 0 ? 'success' : 'neutral'}>
            referenced by containers
          </StatusBadge>
        </div>
        <div className="summary-card">
          <span className="summary-label">Total size</span>
          <span className="summary-value">{images ? formatBytes(totalBytes) : '—'}</span>
          <StatusBadge tone="neutral">on disk</StatusBadge>
        </div>
      </div>

      <Card
        title="Local images"
        subtitle="Source: Podman libpod API /libpod/images/json."
      >
        <DataTable
          columns={columns}
          rows={images ?? []}
          rowKey={(image) => image.id}
          loading={loading}
          error={error ?? undefined}
          onRetry={() => void load()}
          emptyTitle="No local images"
          emptyDescription="No images were returned by the rootless Podman engine."
        />
      </Card>

      <Card
        title="Local OCI registry"
        subtitle="Distribution registry at 127.0.0.1:5000. Promotion copies manifests server-side; nothing is deleted."
      >
        {registryError && <div className="form-error">{registryError}</div>}

        {repositories && repositories.length === 0 && (
          <EmptyState
            title="Registry is empty"
            description="Push an image with: podman tag <image> 127.0.0.1:5000/<repository>:<tag> && podman push 127.0.0.1:5000/<repository>:<tag>"
          />
        )}

        {repositories && repositories.length > 0 && (
          <div className="filter-bar">
            <div className="filter-field">
              <label htmlFor="registry-repository" className="form-label">
                Repository
              </label>
              <select
                id="registry-repository"
                className="form-control"
                value={selectedRepo}
                onChange={(event) => setSelectedRepo(event.target.value)}
              >
                <option value="">Select a repository</option>
                {repositories.map((repo) => (
                  <option key={repo} value={repo}>
                    {repo}
                  </option>
                ))}
              </select>
            </div>
            <div className="filter-field">
              <label htmlFor="registry-tag" className="form-label">
                Tag
              </label>
              <select
                id="registry-tag"
                className="form-control"
                value={selectedTag}
                disabled={tags.length === 0}
                onChange={(event) => setSelectedTag(event.target.value)}
              >
                {tags.length === 0 && <option value="">No tags</option>}
                {tags.map((tag) => (
                  <option key={tag} value={tag}>
                    {tag}
                  </option>
                ))}
              </select>
            </div>
          </div>
        )}

        {manifest && (
          <div className="table-wrap mb-4">
            <table className="data-table">
              <tbody>
                <tr>
                  <th>Digest</th>
                  <td>
                    <code>{manifest.digest ?? '—'}</code>
                  </td>
                </tr>
                <tr>
                  <th>Media type</th>
                  <td>{manifest.media_type}</td>
                </tr>
                <tr>
                  <th>Size</th>
                  <td>
                    {formatBytes(manifest.size_bytes)} ({manifest.layers} layers,{' '}
                    {formatBytes(manifest.layer_bytes)} compressed)
                  </td>
                </tr>
                <tr>
                  <th>Created</th>
                  <td>{manifest.created ?? '—'}</td>
                </tr>
              </tbody>
            </table>
          </div>
        )}

        {selectedRepo && selectedTag && (
          <form onSubmit={(event) => void promote(event)}>
            <div className="filter-bar">
              <div className="filter-field">
                <label htmlFor="promote-target" className="form-label">
                  Target repository
                </label>
                <input
                  id="promote-target"
                  className="form-control"
                  value={targetRepo}
                  placeholder="forgeops/prod-api"
                  onChange={(event) => setTargetRepo(event.target.value)}
                />
              </div>
              <div className="filter-field">
                <label htmlFor="promote-tag" className="form-label">
                  Target tag
                </label>
                <input
                  id="promote-tag"
                  className="form-control"
                  value={targetTag}
                  placeholder="stable"
                  onChange={(event) => setTargetTag(event.target.value)}
                />
              </div>
            </div>
            <label className="form-check mb-3">
              <input
                type="checkbox"
                checked={overwrite}
                onChange={(event) => setOverwrite(event.target.checked)}
              />
              Overwrite an existing target tag
            </label>
            {registryNotice && (
              <div
                className={registryNotice.tone === 'error' ? 'form-error' : 'notice'}
                role="status"
              >
                {registryNotice.text}
              </div>
            )}
            <div className="form-actions">
              <Button
                type="submit"
                variant="primary"
                disabled={registryBusy || !targetRepo || !targetTag}
              >
                {registryBusy ? 'Promoting…' : 'Promote manifest'}
              </Button>
            </div>
          </form>
        )}
      </Card>

      <Card
        title="Cleanup proposals"
        subtitle="Heuristic review list. Nothing is deleted automatically and deletion is not exposed."
      >
        {cleanup === null ? (
          <EmptyState
            title="No proposal data"
            description="The registry is unavailable or no image metadata could be read."
          />
        ) : (
          <>
            <p className="muted small">
              {cleanup.note} Scanned {cleanup.scanned_repositories} repositories.
              Local image cross-check{' '}
              {cleanup.images_available ? 'available' : 'unavailable'}.
            </p>
            {cleanup.proposed.length === 0 ? (
              <EmptyState
                title="Nothing proposed"
                description="No superseded, locally unreferenced tags were found."
              />
            ) : (
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Repository</th>
                      <th>Tag</th>
                      <th>Size</th>
                      <th>Newer tag</th>
                      <th>Reason</th>
                    </tr>
                  </thead>
                  <tbody>
                    {cleanup.proposed.map((proposal) => (
                      <tr key={`${proposal.repository}:${proposal.tag}`}>
                        <td>{proposal.repository}</td>
                        <td>
                          <code>{proposal.tag}</code>
                        </td>
                        <td>{formatBytes(proposal.size_bytes)}</td>
                        <td>{proposal.newer_tag}</td>
                        <td>{proposal.reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}
      </Card>
    </div>
  );
}
