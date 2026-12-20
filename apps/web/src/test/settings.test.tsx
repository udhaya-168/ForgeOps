import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';
import { App } from '../App';
import { setToken } from '../lib/api';
import { ThemeProvider } from '../theme/ThemeProvider';

const SETTINGS = {
  app_name: 'ForgeOps Test',
  version: '0.2.0',
  environment: 'test',
  database_dialect: 'sqlite',
  token_ttl_minutes: 480,
  request_timeout_seconds: 1,
  integrations: [
    { name: 'Gitea', endpoint: 'http://127.0.0.1:3001' },
    { name: 'Jenkins', endpoint: 'http://127.0.0.1:8082' },
    { name: 'Podman socket', endpoint: '/run/user/1000/podman/podman.sock' },
  ],
};

const AI_CONFIG = {
  provider: 'openai-compatible',
  endpoint: 'http://127.0.0.1:9999/v1',
  model: 'test-model',
  enabled: false,
  timeout_seconds: 30,
  api_key_set: true,
  api_key_masked: '••••abcd',
  updated_at: '2026-12-20T00:00:00Z',
  updated_by: 'admin',
};

type Route = { body: unknown; status?: number };

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

function mockRoutes(routes: Record<string, Route>) {
  const merged: Record<string, Route> = {
    '/api/v1/settings/ai/history': { body: [] },
    ...routes,
  };
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const url = new URL(String(input), 'http://localhost');
    const route = merged[url.pathname];
    if (!route) throw new Error(`Unexpected request: ${url.pathname}`);
    return jsonResponse(route.body, route.status ?? 200);
  });
}

function renderSettings() {
  setToken('test-token');
  return render(
    <ThemeProvider>
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={['/settings']}>
        <App />
      </MemoryRouter>
    </ThemeProvider>,
  );
}

beforeEach(() => {
  localStorage.clear();
  document.documentElement.removeAttribute('data-theme');
  vi.restoreAllMocks();
});

test('renders non-secret runtime settings and integration endpoints', async () => {
  const fetchMock = mockRoutes({
    '/api/v1/settings': { body: SETTINGS },
    '/api/v1/settings/ai': { body: AI_CONFIG },
  });

  renderSettings();

  expect(
    screen.getByRole('heading', { name: 'Settings' }),
  ).toBeInTheDocument();
  expect(
    await screen.findByText('Active theme: dark (resolved: dark)'),
  ).toBeInTheDocument();
  expect(screen.getAllByText('ForgeOps Test').length).toBeGreaterThan(0);
  expect(screen.getByText('480 min')).toBeInTheDocument();
  expect(screen.getByText('480 minutes')).toBeInTheDocument();
  expect(screen.getByText('1 seconds')).toBeInTheDocument();
  expect(screen.getByText('http://127.0.0.1:3001')).toBeInTheDocument();
  expect(screen.getByText('http://127.0.0.1:8082')).toBeInTheDocument();
  expect(
    screen.getByText('/run/user/1000/podman/podman.sock'),
  ).toBeInTheDocument();
  const paths = fetchMock.mock.calls.map(([input]) => String(input));
  expect(paths).toContain('/api/v1/settings');
  expect(paths).toContain('/api/v1/settings/ai');
});

test('applies and persists the theme from the Settings page', async () => {
  mockRoutes({
    '/api/v1/settings': { body: SETTINGS },
    '/api/v1/settings/ai': { body: AI_CONFIG },
  });

  renderSettings();

  expect(
    await screen.findByText('Active theme: dark (resolved: dark)'),
  ).toBeInTheDocument();
  const group = screen.getByRole('group', {
    name: 'Settings appearance theme',
  });
  fireEvent.click(within(group).getByRole('button', { name: 'Light theme' }));

  expect(
    screen.getByText('Active theme: light (resolved: light)'),
  ).toBeInTheDocument();
  expect(document.documentElement).toHaveAttribute('data-theme', 'light');
  expect(localStorage.getItem('forgeops.theme')).toBe('light');
});

test('shows the API error when runtime settings fail', async () => {
  mockRoutes({
    '/api/v1/settings': { body: { detail: 'Settings unavailable' }, status: 503 },
    '/api/v1/settings/ai': { body: AI_CONFIG },
  });

  renderSettings();

  expect(await screen.findByText('Settings unavailable')).toBeInTheDocument();
});

test('renders the AI provider card with a masked stored key', async () => {
  mockRoutes({
    '/api/v1/settings': { body: SETTINGS },
    '/api/v1/settings/ai': { body: AI_CONFIG },
  });

  renderSettings();

  expect(await screen.findByText('Stored key: ••••abcd · updated by admin')).toBeInTheDocument();
  expect(screen.getByLabelText('Model')).toHaveValue('test-model');
  expect(screen.getByLabelText('API endpoint')).toHaveValue('http://127.0.0.1:9999/v1');
  expect(screen.getByLabelText('API key')).toHaveValue('');
  expect(screen.getByRole('button', { name: 'Test connection' })).toBeEnabled();
});

test('saves AI provider settings and sends a new key only when typed', async () => {
  const fetchMock = mockRoutes({
    '/api/v1/settings': { body: SETTINGS },
    '/api/v1/settings/ai': { body: AI_CONFIG },
  });

  renderSettings();
  await screen.findByText('Stored key: ••••abcd · updated by admin');

  fireEvent.change(screen.getByLabelText('API key'), {
    target: { value: 'sk-new-key-value' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Save AI provider' }));

  expect(await screen.findByText('AI provider settings saved.')).toBeInTheDocument();

  const putCall = fetchMock.mock.calls.find(([, init]) => init?.method === 'PUT');
  expect(putCall).toBeDefined();
  const payload = JSON.parse(String(putCall![1]!.body));
  expect(payload).toMatchObject({
    provider: 'openai-compatible',
    endpoint: 'http://127.0.0.1:9999/v1',
    model: 'test-model',
    enabled: false,
    timeout_seconds: 30,
    api_key: 'sk-new-key-value',
  });
  expect(screen.getByLabelText('API key')).toHaveValue('');
});

test('tests the AI provider connection and shows the result', async () => {
  const fetchMock = mockRoutes({
    '/api/v1/settings': { body: SETTINGS },
    '/api/v1/settings/ai': { body: AI_CONFIG },
    '/api/v1/settings/ai/test': {
      body: {
        ok: true,
        provider: 'openai-compatible',
        model: 'test-model',
        latency_ms: 42,
        reply: 'pong',
        prompt_tokens: 9,
        completion_tokens: 1,
      },
    },
  });

  renderSettings();
  await screen.findByText('Stored key: ••••abcd · updated by admin');

  fireEvent.click(screen.getByRole('button', { name: 'Test connection' }));

  expect(
    await screen.findByText('Provider responded in 42 ms: pong'),
  ).toBeInTheDocument();
  expect(
    fetchMock.mock.calls.some(([input]) => String(input) === '/api/v1/settings/ai/test'),
  ).toBe(true);
});

test('shows an administrator notice when AI settings are forbidden', async () => {
  mockRoutes({
    '/api/v1/settings': { body: SETTINGS },
    '/api/v1/settings/ai': {
      body: { detail: 'Insufficient permissions' },
      status: 403,
    },
  });

  renderSettings();

  expect(
    await screen.findByText(
      'Administrator access is required to manage AI provider settings.',
    ),
  ).toBeInTheDocument();
  await waitFor(() => {
    expect(screen.queryByLabelText('Model')).not.toBeInTheDocument();
  });
});


test('renders recent AI request history with usage', async () => {
  mockRoutes({
    '/api/v1/settings': { body: SETTINGS },
    '/api/v1/settings/ai': { body: AI_CONFIG },
    '/api/v1/settings/ai/history': {
      body: [
        {
          created_at: '2026-12-20T00:00:00+00:00',
          actor: 'admin',
          provider: 'openai-compatible',
          model: 'test-model',
          purpose: 'connection-test',
          outcome: 'success',
          latency_ms: 42,
          detail: null,
          prompt_tokens: 9,
          completion_tokens: 1,
        },
      ],
    },
  });

  renderSettings();

  expect(await screen.findByText('Recent AI requests')).toBeInTheDocument();
  expect(screen.getByText('connection-test')).toBeInTheDocument();
  expect(screen.getByText('42 ms')).toBeInTheDocument();
  expect(screen.getByText('9 / 1')).toBeInTheDocument();
});
