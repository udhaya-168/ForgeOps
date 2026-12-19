import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, EmptyState, Spinner, StatusBadge, Button } from '../components/ui/primitives';
import { PageHeader } from '../components/ui/PageHeader';
import { apiGet, type ApiError } from '../lib/api';

type Target = {
  job?: string;
  instance?: string;
  health?: string;
  lastError?: string;
  lastScrape?: string;
  scrapeUrl?: string;
};

function tone(health?: string) {
  if (health === 'up') return 'success' as const;
  if (health === 'down') return 'error' as const;
  return 'neutral' as const;
}

export function MonitoringPage() {
  const navigate = useNavigate();
  const [targets, setTargets] = useState<Target[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiGet<Target[]>('/api/v1/monitoring/targets');
      setTargets(data);
    } catch (e) {
      const err = e as ApiError;
      if (err.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setError(err.message || 'Failed to load targets');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, []);

  const up = targets?.filter((t) => t.health === 'up').length ?? 0;
  const total = targets?.length ?? 0;

  return (
    <div className="page">
      <PageHeader
        title="Monitoring"
        description="Prometheus scrape targets and health."
        actions={<Button variant="secondary" onClick={load}>Refresh</Button>}
      />

      <div className="summary-grid">
        <div className="summary-card">
          <span className="summary-label">Targets up</span>
          <span className="summary-value">{total === 0 ? '—' : `${up}/${total}`}</span>
          <StatusBadge tone={total > 0 && up === total ? 'success' : total === 0 ? 'neutral' : 'warning'}>
            {total === 0 ? 'unknown' : up === total ? 'all up' : 'degraded'}
          </StatusBadge>
        </div>
      </div>

      <Card title="Scrape targets" subtitle="Source: Prometheus /api/v1/targets">
        {loading && <Spinner label="Loading targets…" />}
        {!loading && error && <div className="error-state" role="alert"><p>{error}</p></div>}
        {!loading && !error && targets && targets.length === 0 && (
          <EmptyState title="No targets" description="Prometheus returned no active targets." />
        )}
        {!loading && !error && targets && targets.length > 0 && (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Job</th>
                  <th>Instance</th>
                  <th>Health</th>
                  <th>Last scrape</th>
                  <th>Last error</th>
                </tr>
              </thead>
              <tbody>
                {targets.map((t, i) => (
                  <tr key={`${t.job}-${t.instance}-${i}`}>
                    <td>{t.job || '—'}</td>
                    <td><code>{t.instance || '—'}</code></td>
                    <td><StatusBadge tone={tone(t.health)}>{t.health || 'unknown'}</StatusBadge></td>
                    <td>{t.lastScrape ? new Date(t.lastScrape).toLocaleString() : '—'}</td>
                    <td className="muted">{t.lastError || '—'}</td>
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
