import { useCallback, useEffect, useState, type FormEvent } from 'react';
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
import { apiGet, apiPost, apiPut, type ApiError } from '../lib/api';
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

type AiConfig = {
  provider: string;
  endpoint: string;
  model: string;
  enabled: boolean;
  timeout_seconds: number;
  api_key_set: boolean;
  api_key_masked: string | null;
  updated_at: string | null;
  updated_by: string | null;
};

type AiRequest = {
  created_at: string;
  actor: string;
  provider: string;
  model: string;
  purpose: string;
  outcome: 'success' | 'failure';
  latency_ms: number | null;
  detail: string | null;
  prompt_tokens: number | null;
  completion_tokens: number | null;
};

type AiTestResult = {
  ok: boolean;
  provider: string;
  model: string;
  latency_ms: number;
  reply: string;
  prompt_tokens: number | null;
  completion_tokens: number | null;
};

type AiForm = {
  provider: string;
  endpoint: string;
  model: string;
  apiKey: string;
  enabled: boolean;
  timeoutSeconds: number;
};

const EMPTY_AI_FORM: AiForm = {
  provider: 'openai-compatible',
  endpoint: '',
  model: '',
  apiKey: '',
  enabled: false,
  timeoutSeconds: 30,
};

export function SettingsPage() {
  const navigate = useNavigate();
  const { preference, resolved } = useTheme();
  const [settings, setSettings] = useState<RuntimeSettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [aiConfig, setAiConfig] = useState<AiConfig | null>(null);
  const [aiHistory, setAiHistory] = useState<AiRequest[]>([]);
  const [aiForm, setAiForm] = useState<AiForm>(EMPTY_AI_FORM);
  const [aiError, setAiError] = useState<string | null>(null);
  const [aiNotice, setAiNotice] = useState<{ tone: 'success' | 'error'; text: string } | null>(null);
  const [aiBusy, setAiBusy] = useState(false);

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

  const loadAi = useCallback(async () => {
    setAiError(null);
    try {
      const data = await apiGet<AiConfig>('/api/v1/settings/ai');
      setAiConfig(data);
      setAiForm({
        provider: data.provider,
        endpoint: data.endpoint,
        model: data.model,
        apiKey: '',
        enabled: data.enabled,
        timeoutSeconds: data.timeout_seconds,
      });
      try {
        const history = await apiGet<AiRequest[]>('/api/v1/settings/ai/history?limit=10');
        setAiHistory(history);
      } catch {
        setAiHistory([]);
      }
    } catch (e) {
      const err = e as ApiError;
      if (err.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      if (err.status === 403) {
        setAiError('Administrator access is required to manage AI provider settings.');
        return;
      }
      setAiError(err.message || 'Failed to load AI provider settings');
    }
  }, [navigate]);

  useEffect(() => {
    void load();
    void loadAi();
  }, [load, loadAi]);

  const saveAi = async (event: FormEvent) => {
    event.preventDefault();
    setAiBusy(true);
    setAiNotice(null);
    try {
      const payload: Record<string, unknown> = {
        provider: aiForm.provider,
        endpoint: aiForm.endpoint,
        model: aiForm.model,
        enabled: aiForm.enabled,
        timeout_seconds: aiForm.timeoutSeconds,
      };
      if (aiForm.apiKey) payload.api_key = aiForm.apiKey;
      const data = await apiPut<AiConfig>('/api/v1/settings/ai', payload);
      setAiConfig(data);
      setAiForm((form) => ({ ...form, apiKey: '' }));
      setAiNotice({ tone: 'success', text: 'AI provider settings saved.' });
    } catch (e) {
      const err = e as ApiError;
      setAiNotice({ tone: 'error', text: err.message || 'Failed to save AI provider settings' });
    } finally {
      setAiBusy(false);
    }
  };

  const testAi = async () => {
    setAiBusy(true);
    setAiNotice(null);
    try {
      const result = await apiPost<AiTestResult>('/api/v1/settings/ai/test', {});
      setAiNotice({
        tone: 'success',
        text: `Provider responded in ${result.latency_ms} ms: ${result.reply}`,
      });
      await loadAi();
    } catch (e) {
      const err = e as ApiError;
      setAiNotice({ tone: 'error', text: err.message || 'AI provider test failed' });
    } finally {
      setAiBusy(false);
    }
  };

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

          <Card
            title="AI provider"
            subtitle="External model APIs only. The API key is encrypted at rest and never returned to the browser."
          >
            {aiError && <div className="notice">{aiError}</div>}

            {aiConfig && !aiError && (
              <form onSubmit={(event) => void saveAi(event)}>
                <div className="filter-bar">
                  <div className="filter-field">
                    <label htmlFor="ai-provider" className="form-label">
                      Provider
                    </label>
                    <select
                      id="ai-provider"
                      className="form-control"
                      value={aiForm.provider}
                      onChange={(event) =>
                        setAiForm((form) => ({ ...form, provider: event.target.value }))
                      }
                    >
                      <option value="openai-compatible">OpenAI-compatible</option>
                      <option value="openai">OpenAI</option>
                      <option value="anthropic">Anthropic</option>
                      <option value="gemini">Google Gemini</option>
                    </select>
                  </div>
                  <div className="filter-field">
                    <label htmlFor="ai-model" className="form-label">
                      Model
                    </label>
                    <input
                      id="ai-model"
                      className="form-control"
                      value={aiForm.model}
                      placeholder="gpt-4o-mini"
                      onChange={(event) =>
                        setAiForm((form) => ({ ...form, model: event.target.value }))
                      }
                    />
                  </div>
                </div>

                <div className="mb-3">
                  <label htmlFor="ai-endpoint" className="form-label">
                    API endpoint
                  </label>
                  <input
                    id="ai-endpoint"
                    className="form-control"
                    value={aiForm.endpoint}
                    placeholder="https://api.openai.com/v1"
                    onChange={(event) =>
                      setAiForm((form) => ({ ...form, endpoint: event.target.value }))
                    }
                  />
                </div>

                <div className="mb-3">
                  <label htmlFor="ai-api-key" className="form-label">
                    API key
                  </label>
                  <input
                    id="ai-api-key"
                    type="password"
                    autoComplete="off"
                    className="form-control"
                    value={aiForm.apiKey}
                    placeholder={
                      aiConfig.api_key_set
                        ? 'Leave blank to keep the stored key'
                        : 'Provider API key'
                    }
                    onChange={(event) =>
                      setAiForm((form) => ({ ...form, apiKey: event.target.value }))
                    }
                  />
                  <p className="form-hint">
                    Stored key: {aiConfig.api_key_masked ?? 'none'}
                    {aiConfig.updated_by ? ` · updated by ${aiConfig.updated_by}` : ''}
                  </p>
                </div>

                <div className="filter-bar">
                  <div className="filter-field">
                    <label htmlFor="ai-timeout" className="form-label">
                      Request timeout (seconds)
                    </label>
                    <input
                      id="ai-timeout"
                      type="number"
                      min={1}
                      max={120}
                      className="form-control"
                      value={aiForm.timeoutSeconds}
                      onChange={(event) =>
                        setAiForm((form) => ({
                          ...form,
                          timeoutSeconds: Number(event.target.value),
                        }))
                      }
                    />
                  </div>
                  <label className="form-check">
                    <input
                      type="checkbox"
                      checked={aiForm.enabled}
                      onChange={(event) =>
                        setAiForm((form) => ({ ...form, enabled: event.target.checked }))
                      }
                    />
                    Enable this AI provider
                  </label>
                </div>

                {aiNotice && (
                  <div
                    className={aiNotice.tone === 'error' ? 'form-error' : 'notice'}
                    role="status"
                  >
                    {aiNotice.text}
                  </div>
                )}

                <div className="form-actions">
                  <Button
                    type="button"
                    variant="secondary"
                    onClick={() => void testAi()}
                    disabled={aiBusy || !aiConfig.api_key_set}
                  >
                    Test connection
                  </Button>
                  <Button type="submit" variant="primary" disabled={aiBusy}>
                    {aiBusy ? 'Working…' : 'Save AI provider'}
                  </Button>
                </div>
              </form>
            )}

            {aiHistory.length > 0 && (
              <div className="table-wrap">
                <table className="data-table">
                  <caption className="form-label">Recent AI requests</caption>
                  <thead>
                    <tr>
                      <th>Time</th>
                      <th>Purpose</th>
                      <th>Model</th>
                      <th>Outcome</th>
                      <th>Latency</th>
                      <th>Tokens</th>
                    </tr>
                  </thead>
                  <tbody>
                    {aiHistory.map((entry, index) => (
                      <tr key={`${entry.created_at}-${index}`}>
                        <td className="nowrap">{entry.created_at}</td>
                        <td>{entry.purpose}</td>
                        <td>{entry.model}</td>
                        <td>
                          <StatusBadge tone={entry.outcome === 'success' ? 'success' : 'error'}>
                            {entry.outcome}
                          </StatusBadge>
                        </td>
                        <td>{entry.latency_ms ?? '—'} ms</td>
                        <td>
                          {entry.prompt_tokens ?? '—'} / {entry.completion_tokens ?? '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
