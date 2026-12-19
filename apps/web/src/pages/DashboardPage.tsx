import { useEffect, useState } from 'react';
import { Card, EmptyState, Spinner, StatusBadge } from '../components/ui/primitives';
import { PageHeader } from '../components/ui/PageHeader';
import { useNavigate } from 'react-router-dom';
import { useTheme } from '../theme/ThemeProvider';

export function DashboardPage() {
  useTheme();

  const [summary, setSummary] = useState<any>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const navigate = useNavigate();

  useEffect(() => {
    let cancelled = false;

    async function fetchSummary() {
      try {
        const storedToken = localStorage.getItem('forgeops.token');
        const response = await fetch('/api/v1/summary', {
          headers: storedToken
            ? { Authorization: `Bearer ${storedToken}` }
            : {},
          credentials: 'same-origin',
        });

        if (response.status === 401) {
          setError('Not authenticated');
          navigate('/login', { replace: true });
          return;
        }

        if (!response.ok) throw new Error('Network error');
        const data = await response.json();
        setSummary(data);
      } catch (e) {
        setError((e as Error).message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    fetchSummary();

    const interval = setInterval(fetchSummary, 30_000);
    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, [navigate]);

  if (loading) return <Spinner label="Loading dashboard…"/>;
  if (error) return <div className="error-state" role="alert"><p>{error}</p></div>;

  if (!summary) return <EmptyState title="Dashboard" description="No data yet."/>;

  const serviceCards = summary.services?.map((s: any) => (
    <li key={s.name}>
      <span>{s.name}</span>
      <StatusBadge tone={s.status === 'up' ? 'success' : s.status === 'degraded' ? 'warning' : 'error'}>
        {s.version ?? s.detail ?? '—'}
      </StatusBadge>
    </li>
  )) || [];

  const toneForStatus = (status: string) => status === 'up' ? 'success' : status === 'degraded' ? 'warning' : 'error';

  const sectionMetrics = summary.sections?.map((s: any) => {
    const labels = Object.entries(s.metrics || {}).map(([k, v]: [string, any]) => `${k}: ${v}`);
    return <li key={s.name}>{s.name}: {labels.join(', ')}</li>;
  }) || [];

  return (
    <div className="page">
      <PageHeader
        title="Dashboard"
        description="Platform summary, system health and recent activity."
      />

      <div className="summary-grid">
        <div className="summary-card">
          <span className="summary-label">Platform status</span>
          <span className="summary-value">{summary.status.toUpperCase()}</span>
          <StatusBadge tone={toneForStatus(summary.status)}>{summary.status}</StatusBadge>
        </div>

        <Card title="Platform services" subtitle="Real status from the platform API">
          <ul className="service-list">{serviceCards}</ul>
        </Card>

        <Card title="Dashboard metrics" subtitle="Headline numbers from upstream services">
          <ul className="service-list">{sectionMetrics}</ul>
        </Card>
      </div>
    </div>
  );
}
