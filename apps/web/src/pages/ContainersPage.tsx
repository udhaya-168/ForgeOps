import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, EmptyState, Spinner, StatusBadge, Button } from '../components/ui/primitives';
import { PageHeader } from '../components/ui/PageHeader';
import { apiGet, type ApiError } from '../lib/api';

type Container = {
  id: string;
  name: string;
  image: string;
  state: string;
  status: string;
  ports: string[];
};

function toneForState(state?: string) {
  if (state === 'running') return 'success' as const;
  if (state === 'exited') return 'neutral' as const;
  if (state === 'dead' || state === 'error') return 'error' as const;
  return 'warning' as const;
}

export function ContainersPage() {
  const navigate = useNavigate();
  const [containers, setContainers] = useState<Container[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiGet<Container[]>('/api/v1/containers');
      setContainers(data);
    } catch (e) {
      const err = e as ApiError;
      if (err.status === 401) { navigate('/login', { replace: true }); return; }
      setError(err.message || 'Failed to load containers');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, []);

  const running = containers?.filter((c) => c.state === 'running').length ?? 0;

  return (
    <div className="page">
      <PageHeader title="Container Management" description="Rootless Podman containers on this host." actions={<Button variant="secondary" onClick={load}>Refresh</Button>} />

      <div className="summary-grid">
        <div className="summary-card">
          <span className="summary-label">Containers running</span>
          <span className="summary-value">{containers ? `${running}/${containers.length}` : '—'}</span>
          <StatusBadge tone={containers && running === containers.length ? 'success' : 'warning'}>
            {containers ? (running === containers.length ? 'all running' : 'attention') : 'unknown'}
          </StatusBadge>
        </div>
      </div>

      <Card title="Containers" subtitle="Source: Podman libpod API (rootless socket)">
        {loading && <Spinner label="Loading containers…" />}
        {!loading && error && <div className="error-state" role="alert"><p>{error}</p></div>}
        {!loading && !error && containers && containers.length === 0 && (
          <EmptyState title="No containers" description="No containers were returned by Podman." />
        )}
        {!loading && !error && containers && containers.length > 0 && (
          <div className="table-wrap">
            <table className="data-table">
              <thead><tr><th>Name</th><th>Image</th><th>State</th><th>Status</th><th>Ports</th></tr></thead>
              <tbody>
                {containers.map((c) => (
                  <tr key={c.id || c.name}>
                    <td><code>{c.name}</code></td>
                    <td className="muted">{c.image}</td>
                    <td><StatusBadge tone={toneForState(c.state)}>{c.state}</StatusBadge></td>
                    <td>{c.status || '—'}</td>
                    <td className="muted">{c.ports?.length ? c.ports.join(', ') : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
