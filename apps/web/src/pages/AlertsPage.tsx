import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, EmptyState, Spinner, StatusBadge, Button } from '../components/ui/primitives';
import { PageHeader } from '../components/ui/PageHeader';
import { apiGet, type ApiError } from '../lib/api';

type Alert = {
  labels?: Record<string, string>;
  annotations?: Record<string, string>;
  status?: { state?: string };
  startsAt?: string;
  endsAt?: string;
  generatorURL?: string;
};

function toneForSeverity(severity?: string) {
  if (severity === 'critical') return 'error' as const;
  if (severity === 'warning') return 'warning' as const;
  if (severity === 'info') return 'info' as const;
  return 'neutral' as const;
}

export function AlertsPage() {
  const navigate = useNavigate();
  const [alerts, setAlerts] = useState<Alert[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiGet<Alert[]>('/api/v1/alerts');
      setAlerts(data);
    } catch (e) {
      const err = e as ApiError;
      if (err.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setError(err.message || 'Failed to load alerts');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="page">
      <PageHeader
        title="Alerts"
        description="Active alerts from Alertmanager (unsilenced, uninhibited)."
        actions={<Button variant="secondary" onClick={load}>Refresh</Button>}
      />

      <Card title="Active alerts" subtitle="Source: Alertmanager /api/v2/alerts">
        {loading && <Spinner label="Loading alerts…" />}
        {!loading && error && <div className="error-state" role="alert"><p>{error}</p></div>}
        {!loading && !error && alerts && alerts.length === 0 && (
          <EmptyState
            title="No active alerts"
            description="Alertmanager reports no active, unsilenced alerts right now."
          />
        )}
        {!loading && !error && alerts && alerts.length > 0 && (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Alert</th>
                  <th>Severity</th>
                  <th>State</th>
                  <th>Summary</th>
                  <th>Started</th>
                </tr>
              </thead>
              <tbody>
                {alerts.map((a, i) => {
                  const name = a.labels?.alertname || 'Alert';
                  const severity = a.labels?.severity || 'unknown';
                  const summary = a.annotations?.summary || a.annotations?.description || '—';
                  const state = a.status?.state || 'unknown';
                  const started = a.startsAt ? new Date(a.startsAt).toLocaleString() : '—';
                  return (
                    <tr key={`${name}-${i}`}>
                      <td>{name}</td>
                      <td><StatusBadge tone={toneForSeverity(severity)}>{severity}</StatusBadge></td>
                      <td><StatusBadge tone={state === 'active' ? 'error' : 'neutral'}>{state}</StatusBadge></td>
                      <td>{summary}</td>
                      <td>{started}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
