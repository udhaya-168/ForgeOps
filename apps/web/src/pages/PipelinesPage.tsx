import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, EmptyState, Spinner, StatusBadge, Button } from '../components/ui/primitives';
import { PageHeader } from '../components/ui/PageHeader';
import { apiGet, type ApiError } from '../lib/api';

type Job = {
  name: string;
  color: string;
  url?: string;
  last_build?: {
    number: number;
    result: string | null;
    timestamp: number;
    duration_ms: number;
    building: boolean;
    url?: string;
  } | null;
};

function toneForColor(color?: string) {
  const c = (color || '').replace('_anime', '');
  if (c === 'blue') return 'success' as const;
  if (c === 'red') return 'error' as const;
  if (c === 'yellow') return 'warning' as const;
  return 'neutral' as const;
}

function labelForColor(color?: string) {
  const c = (color || '').replace('_anime', '');
  if ((color || '').includes('_anime')) return 'running';
  if (c === 'blue') return 'success';
  if (c === 'red') return 'failed';
  if (c === 'yellow') return 'unstable';
  if (c === 'notbuilt') return 'not built';
  if (c === 'disabled') return 'disabled';
  return c || 'unknown';
}

export function PipelinesPage() {
  const navigate = useNavigate();
  const [jobs, setJobs] = useState<Job[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiGet<Job[]>('/api/v1/pipelines/jobs');
      setJobs(data);
    } catch (e) {
      const err = e as ApiError;
      if (err.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setError(err.message || 'Failed to load pipelines');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, []);

  return (
    <div className="page">
      <PageHeader
        title="CI/CD Pipelines"
        description="Jenkins jobs and last build status."
        actions={<Button variant="secondary" onClick={load}>Refresh</Button>}
      />

      <Card title="Jobs" subtitle="Source: Jenkins /api/json">
        {loading && <Spinner label="Loading pipelines…" />}
        {!loading && error && <div className="error-state" role="alert"><p>{error}</p></div>}
        {!loading && !error && jobs && jobs.length === 0 && (
          <EmptyState title="No jobs" description="Jenkins returned no jobs." />
        )}
        {!loading && !error && jobs && jobs.length > 0 && (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Job</th>
                  <th>Status</th>
                  <th>Last build</th>
                  <th>Result</th>
                  <th>Duration</th>
                  <th>When</th>
                </tr>
              </thead>
              <tbody>
                {jobs.map((j) => (
                  <tr key={j.name}>
                    <td>{j.url ? <a href={j.url} target="_blank" rel="noreferrer">{j.name}</a> : j.name}</td>
                    <td><StatusBadge tone={toneForColor(j.color)}>{labelForColor(j.color)}</StatusBadge></td>
                    <td>{j.last_build ? `#${j.last_build.number}` : '—'}</td>
                    <td>{j.last_build?.result || (j.last_build?.building ? 'BUILDING' : '—')}</td>
                    <td>{j.last_build ? `${(j.last_build.duration_ms / 1000).toFixed(1)}s` : '—'}</td>
                    <td>{j.last_build?.timestamp ? new Date(j.last_build.timestamp).toLocaleString() : '—'}</td>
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
