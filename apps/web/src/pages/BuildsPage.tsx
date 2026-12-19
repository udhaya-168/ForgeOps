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

function resultTone(result?: string | null, building?: boolean) {
  if (building) return 'warning' as const;
  if (result === 'SUCCESS') return 'success' as const;
  if (result === 'FAILURE') return 'error' as const;
  if (result === 'UNSTABLE') return 'warning' as const;
  return 'neutral' as const;
}

export function BuildsPage() {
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
      if (err.status === 401) { navigate('/login', { replace: true }); return; }
      setError(err.message || 'Failed to load builds');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, []);

  const builds = (jobs || []).filter((j) => j.last_build).map((j) => ({ job: j.name, jobUrl: j.url, ...j.last_build! }));

  return (
    <div className="page">
      <PageHeader title="Build Management" description="Recent Jenkins builds (last build per job)." actions={<Button variant="secondary" onClick={load}>Refresh</Button>} />
      <Card title="Latest builds" subtitle="Source: Jenkins job lastBuild">
        {loading && <Spinner label="Loading builds…" />}
        {!loading && error && <div className="error-state" role="alert"><p>{error}</p></div>}
        {!loading && !error && builds.length === 0 && (
          <EmptyState title="No builds" description="No Jenkins builds were found." />
        )}
        {!loading && !error && builds.length > 0 && (
          <div className="table-wrap">
            <table className="data-table">
              <thead><tr><th>Job</th><th>Build</th><th>Result</th><th>Duration</th><th>When</th></tr></thead>
              <tbody>
                {builds.map((b) => (
                  <tr key={`${b.job}-${b.number}`}>
                    <td>{b.jobUrl ? <a href={b.jobUrl} target="_blank" rel="noreferrer">{b.job}</a> : b.job}</td>
                    <td>{b.url ? <a href={b.url} target="_blank" rel="noreferrer">#{b.number}</a> : `#${b.number}`}</td>
                    <td><StatusBadge tone={resultTone(b.result, b.building)}>{b.building ? 'building' : (b.result || 'unknown')}</StatusBadge></td>
                    <td>{(b.duration_ms / 1000).toFixed(1)}s</td>
                    <td>{b.timestamp ? new Date(b.timestamp).toLocaleString() : '—'}</td>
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
