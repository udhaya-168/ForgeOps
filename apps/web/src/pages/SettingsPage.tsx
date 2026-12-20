import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { PageHeader } from '../components/ui/PageHeader';
import { ThemeSelector } from '../components/ui/ThemeSelector';
import {
  Button,
  Card,
  ErrorState,
  Spinner,
  StatusBadge,
} from '../components/ui/primitives';
import { apiGet, type ApiError } from '../lib/api';
import { useTheme } from '../theme/ThemeProvider';

type Integration = {
  name: string;
  endpoint: string;
};

type RuntimeSettings = {
  app_name: string;
  version: string;
  environment: string;
  database_dialect: string;
  token_ttl_minutes: number;
  request_timeout_seconds: number;
  integrations: Integration[];
};

export function SettingsPage() {
  const navigate = useNavigate();
  const { preference, resolved } = useTheme();
  const [settings, setSettings] = useState<RuntimeSettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiGet<RuntimeSettings>('/api/v1/settings');
      setSettings(data);
    } catch (e) {
      const err = e as ApiError;
      if (err.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setError(err.message || 'Failed to load settings');
    } finally {
      setLoading(false);
    }
  }, [navigate]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="page">
      <PageHeader
        title="Settings"
        description="Read-only runtime configuration and portal appearance preferences. Credentials and secrets are never returned."
        actions={
          <Button variant="secondary" onClick={() => void load()}>
            Refresh
          </Button>
        }
      />

      {loading && !settings && <Spinner label="Loading settings…" />}
      {!loading && error && (
        <ErrorState description={error} onRetry={() => void load()} />
      )}

      {settings && !error && (
        <>
          <div className="summary-grid">
            <div className="summary-card">
              <span className="summary-label">API version</span>
              <span className="summary-value">{settings.version}</span>
              <StatusBadge tone="neutral">{settings.app_name}</StatusBadge>
            </div>
            <div className="summary-card">
              <span className="summary-label">Environment</span>
              <span className="summary-value">{settings.environment}</span>
              <StatusBadge tone="info">runtime</StatusBadge>
            </div>
            <div className="summary-card">
              <span className="summary-label">Database</span>
              <span className="summary-value">{settings.database_dialect}</span>
              <StatusBadge tone="neutral">active dialect</StatusBadge>
            </div>
            <div className="summary-card">
              <span className="summary-label">Session token TTL</span>
              <span className="summary-value">{settings.token_ttl_minutes} min</span>
              <StatusBadge tone="neutral">local JWT</StatusBadge>
            </div>
          </div>

          <div className="dashboard-grid">
            <Card
              title="Appearance"
              subtitle="Theme applies immediately and persists in this browser."
            >
              <ThemeSelector ariaLabel="Settings appearance theme" />
              <p className="muted small">
                Active theme: {preference} (resolved: {resolved})
              </p>
            </Card>

            <Card
              title="Runtime configuration"
              subtitle="Non-secret values reported by the platform API."
            >
              <div className="table-wrap">
                <table className="data-table">
                  <tbody>
                    <tr>
                      <th>Application</th>
                      <td>{settings.app_name}</td>
                    </tr>
                    <tr>
                      <th>Version</th>
                      <td>{settings.version}</td>
                    </tr>
                    <tr>
                      <th>Environment</th>
                      <td>{settings.environment}</td>
                    </tr>
                    <tr>
                      <th>Database dialect</th>
                      <td>{settings.database_dialect}</td>
                    </tr>
                    <tr>
                      <th>Session token TTL</th>
                      <td>{settings.token_ttl_minutes} minutes</td>
                    </tr>
                    <tr>
                      <th>Request timeout</th>
                      <td>{settings.request_timeout_seconds} seconds</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </Card>
          </div>

          <Card
            title="Configured integrations"
            subtitle="Read-only endpoint map. Userinfo, query strings, tokens, and passwords are never exposed."
          >
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Integration</th>
                    <th>Endpoint</th>
                  </tr>
                </thead>
                <tbody>
                  {settings.integrations.map((integration) => (
                    <tr key={integration.name}>
                      <td>{integration.name}</td>
                      <td>
                        <code>{integration.endpoint}</code>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
