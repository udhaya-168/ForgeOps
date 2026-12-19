import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, EmptyState, Spinner, StatusBadge, Button } from '../components/ui/primitives';
import { PageHeader } from '../components/ui/PageHeader';
import { apiGet, type ApiError } from '../lib/api';

type Repo = {
  id: number;
  name: string;
  full_name: string;
  owner: string;
  description: string;
  default_branch: string;
  private: boolean;
  empty: boolean;
  html_url: string;
  updated_at: string;
  language: string;
};

export function SourceControlPage() {
  const navigate = useNavigate();
  const [repos, setRepos] = useState<Repo[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiGet<Repo[]>('/api/v1/source-control/repos');
      setRepos(data);
    } catch (e) {
      const err = e as ApiError;
      if (err.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setError(err.message || 'Failed to load repositories');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, []);

  return (
    <div className="page">
      <PageHeader
        title="Source Control"
        description="Gitea repositories visible to the platform account."
        actions={<Button variant="secondary" onClick={load}>Refresh</Button>}
      />

      <Card title="Repositories" subtitle="Source: Gitea /api/v1/repos/search">
        {loading && <Spinner label="Loading repositories…" />}
        {!loading && error && <div className="error-state" role="alert"><p>{error}</p></div>}
        {!loading && !error && repos && repos.length === 0 && (
          <EmptyState title="No repositories" description="No repositories were returned by Gitea." />
        )}
        {!loading && !error && repos && repos.length > 0 && (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Repository</th>
                  <th>Description</th>
                  <th>Default branch</th>
                  <th>Visibility</th>
                  <th>Updated</th>
                </tr>
              </thead>
              <tbody>
                {repos.map((r) => (
                  <tr key={r.id}>
                    <td>
                      <a href={r.html_url} target="_blank" rel="noreferrer">{r.full_name}</a>
                    </td>
                    <td className="muted">{r.description || '—'}</td>
                    <td><code>{r.default_branch || '—'}</code></td>
                    <td>
                      <StatusBadge tone={r.private ? 'warning' : 'neutral'}>
                        {r.private ? 'private' : 'public'}
                      </StatusBadge>
                    </td>
                    <td>{r.updated_at ? new Date(r.updated_at).toLocaleString() : '—'}</td>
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
