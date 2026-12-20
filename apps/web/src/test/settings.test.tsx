import { fireEvent, render, screen, within } from '@testing-library/react';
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

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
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
  const fetchMock = vi
    .spyOn(globalThis, 'fetch')
    .mockResolvedValue(jsonResponse(SETTINGS));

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
  expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/settings');
});

test('applies and persists the theme from the Settings page', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(jsonResponse(SETTINGS));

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
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(
    jsonResponse({ detail: 'Settings unavailable' }, 503),
  );

  renderSettings();

  expect(await screen.findByText('Settings unavailable')).toBeInTheDocument();
});
