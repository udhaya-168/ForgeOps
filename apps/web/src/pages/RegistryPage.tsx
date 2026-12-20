import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { DataTable, type Column } from '../components/ui/DataTable';
import { PageHeader } from '../components/ui/PageHeader';
import { Button, Card, StatusBadge } from '../components/ui/primitives';
import { apiGet, type ApiError } from '../lib/api';

type RegistryImage = {
  id: string;
  tags: string[];
  created: number | null;
  size_bytes: number;
  containers: number;
  in_use: boolean;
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

  useEffect(() => {
    void load();
  }, [load]);

  const inUse = images?.filter((image) => image.in_use).length ?? 0;
  const totalBytes = images?.reduce((total, image) => total + image.size_bytes, 0) ?? 0;

  return (
    <div className="page">
      <PageHeader
        title="Registry"
        description="Local container image inventory on the rootless Podman engine (read-only)."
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
        subtitle="Source: Podman libpod API /libpod/images/json — no remote registry is contacted."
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
    </div>
  );
}
