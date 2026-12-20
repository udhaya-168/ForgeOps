import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';
import { App } from '../App';
import { setToken } from '../lib/api';
import { ThemeProvider } from '../theme/ThemeProvider';

const DEPLOY_EVENT = {
  timestamp: '2026-12-19T21:49:18+05:30',
  kind: 'deploy',
  outcome: 'success',
  image: 'forgeops-task-api:ci-audit-test',
  serving_port: 3010,
  previous_port: 3000,
  candidate_port: null,
  retired_port: null,
  verify_port: null,
  detail: 'initial rollout',
};

const ROLLBACK_EVENT = {
  timestamp: '2026-12-19T21:49:20+05:30',
  kind: 'rollback',
  outcome: 'success',
  image: null,
  serving_port: 3000,
  previous_port: null,
  candidate_port: null,
  retired_port: 3010,
  verify_port: null,
  detail: 'restored previous backend',
};

const HISTORY = {
  current: {
    available: true,
    serving_upstream: 'api_green',
    serving_port: 3000,
    standby_upstream: 'api_blue',
    standby_port: 3010,
  },
  log_available: true,
  total: 2,
  events: [ROLLBACK_EVENT, DEPLOY_EVENT],
};

function jsonResponse(body: unknown): Response {
  return {
    ok: true,
    status: 200,
    json: async () => body,
  } as Response;
}

function renderPath(path: string) {
  setToken('test-token');
  return render(
    <ThemeProvider>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </ThemeProvider>,
  );
}

beforeEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

test('renders deployments with current routing and deploy history', async () => {
  const fetchMock = vi
    .spyOn(globalThis, 'fetch')
    .mockResolvedValue(jsonResponse(HISTORY));

  renderPath('/deployments');

  expect(
    screen.getByRole('heading', { name: 'Deployment' }),
  ).toBeInTheDocument();
  expect(await screen.findByText('api_green :3000')).toBeInTheDocument();
  expect(screen.getByText('api_blue :3010')).toBeInTheDocument();
  expect(
    screen.getByText('forgeops-task-api:ci-audit-test'),
  ).toBeInTheDocument();
  expect(screen.getByText('3000 → 3010')).toBeInTheDocument();
  expect(screen.getByText('initial rollout')).toBeInTheDocument();
  expect(
    screen.queryByText('restored previous backend'),
  ).not.toBeInTheDocument();
  expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/releases');
});

test('renders release history with both deploy and rollback events', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(jsonResponse(HISTORY));

  renderPath('/releases');

  expect(
    screen.getByRole('heading', { name: 'Release Management' }),
  ).toBeInTheDocument();
  expect(
    await screen.findByText('forgeops-task-api:ci-audit-test'),
  ).toBeInTheDocument();
  expect(screen.getByText('initial rollout')).toBeInTheDocument();
  expect(screen.getByText('restored previous backend')).toBeInTheDocument();
  expect(screen.getByText('3010 → 3000')).toBeInTheDocument();
  expect(screen.getByText('api_green :3000')).toBeInTheDocument();
});

test('renders rollback history and the standby backend', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(jsonResponse(HISTORY));

  renderPath('/rollback');

  expect(
    screen.getByRole('heading', { name: 'Rollback' }),
  ).toBeInTheDocument();
  expect(await screen.findByText('api_blue :3010')).toBeInTheDocument();
  expect(screen.getByText('restored previous backend')).toBeInTheDocument();
  expect(screen.queryByText('initial rollout')).not.toBeInTheDocument();
});

test('shows an empty release state when no history is recorded', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(
    jsonResponse({
      current: {
        available: false,
        serving_upstream: null,
        serving_port: null,
        standby_upstream: null,
        standby_port: null,
      },
      log_available: false,
      total: 0,
      events: [],
    }),
  );

  renderPath('/releases');

  expect(await screen.findByText('No release events')).toBeInTheDocument();
  expect(screen.getByText('log missing')).toBeInTheDocument();
});
