import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';
import { App } from '../App';
import { setToken } from '../lib/api';
import { ThemeProvider } from '../theme/ThemeProvider';

const SUMMARY = {
  user: { username: 'dev-user', role: 'developer' },
  capabilities: { can_request_deployment: true, can_decide_deployment: false },
  projects: [
    {
      id: 1,
      name: 'ForgeOps Platform',
      slug: 'forgeops-platform',
      environment: 'local',
      owner: 'platform-team',
      health: 'configured',
    },
  ],
  environments: ['local'],
  release: {
    current: {
      available: true,
      serving_upstream: 'api_green',
      serving_port: 3000,
      standby_upstream: 'api_blue',
      standby_port: 3010,
    },
    recent: [
      {
        timestamp: '2026-12-20T10:00:00+05:30',
        kind: 'deploy',
        outcome: 'success',
        image: 'forgeops-task-api:ci-9',
        detail: null,
      },
    ],
  },
  pipelines: {
    available: true,
    jobs: [
      {
        name: 'forgeops-pipeline',
        color: 'blue',
        last_build: { number: 7, result: 'SUCCESS', building: false },
      },
    ],
  },
  deployment_requests: [],
  documentation: [{ title: 'Platform overview', path: 'README.md' }],
};

const RESOURCES = {
  level: 'ok',
  reasons: [],
  metrics: { cpu_count: 4, load_1: 0.4, memory_percent: 40, disk_percent: 50 },
  can_schedule: true,
};

const PENDING_REQUEST = {
  id: 4,
  project_id: 1,
  project_name: 'ForgeOps Platform',
  project_slug: 'forgeops-platform',
  requested_by: 'dev-user',
  version: 'ci-9',
  status: 'pending',
  created_at: '2026-12-20T00:00:00+00:00',
  updated_at: '2026-12-20T00:00:00+00:00',
  decided_by: null,
  decision_note: null,
};

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

function renderSelfService() {
  setToken('test-token');
  return render(
    <ThemeProvider>
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={['/self-service']}>
        <App />
      </MemoryRouter>
    </ThemeProvider>,
  );
}

beforeEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

test('renders projects, release routing, pipeline status and documentation', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(jsonResponse(SUMMARY));

  renderSelfService();

  expect(
    await screen.findByRole('heading', { level: 1, name: 'Self-Service Portal' }),
  ).toBeInTheDocument();
  expect(await screen.findByText('api_green')).toBeInTheDocument();
  expect(screen.getByText('port 3000')).toBeInTheDocument();
  expect(screen.getByText('forgeops-pipeline')).toBeInTheDocument();
  expect(screen.getByText('forgeops-task-api:ci-9')).toBeInTheDocument();
  expect(screen.getByText('README.md')).toBeInTheDocument();
});

test('a developer submits a deployment request', async () => {
  const fetchMock = vi
    .spyOn(globalThis, 'fetch')
    .mockImplementation(async (input, init) => {
      const url = new URL(String(input), 'http://localhost');
      const method = init?.method ?? 'GET';
      if (url.pathname === '/api/v1/intelligence/resources') {
        return jsonResponse(RESOURCES);
      }
      if (url.pathname === '/api/v1/self-service' && method === 'GET') {
        return jsonResponse(SUMMARY);
      }
      if (
        url.pathname === '/api/v1/self-service/deployment-requests' &&
        method === 'POST'
      ) {
        return jsonResponse(PENDING_REQUEST, 201);
      }
      throw new Error(`Unexpected request: ${method} ${url.pathname}`);
    });

  renderSelfService();
  await screen.findByText('api_green');

  fireEvent.change(screen.getByLabelText('Image version (optional)'), {
    target: { value: 'ci-9' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Submit request' }));

  expect(
    await screen.findByText('Deployment request submitted for approval.'),
  ).toBeInTheDocument();

  const postCall = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST');
  expect(JSON.parse(String(postCall![1]!.body))).toEqual({
    project_id: 1,
    version: 'ci-9',
  });
});

test('a viewer sees a read-only notice instead of the request form', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(
    jsonResponse({
      ...SUMMARY,
      user: { username: 'viewer-user', role: 'viewer' },
      capabilities: { can_request_deployment: false, can_decide_deployment: false },
    }),
  );

  renderSelfService();

  expect(
    await screen.findByText(
      'Your role can view the portal but cannot request deployments.',
    ),
  ).toBeInTheDocument();
  expect(
    screen.queryByRole('button', { name: 'Submit request' }),
  ).not.toBeInTheDocument();
});

test('an administrator approves a pending request after confirmation', async () => {
  const fetchMock = vi
    .spyOn(globalThis, 'fetch')
    .mockImplementation(async (input, init) => {
      const url = new URL(String(input), 'http://localhost');
      const method = init?.method ?? 'GET';
      if (url.pathname === '/api/v1/intelligence/resources') {
        return jsonResponse(RESOURCES);
      }
      if (url.pathname === '/api/v1/self-service' && method === 'GET') {
        return jsonResponse({
          ...SUMMARY,
          user: { username: 'admin', role: 'admin' },
          capabilities: {
            can_request_deployment: true,
            can_decide_deployment: true,
          },
          deployment_requests: [PENDING_REQUEST],
        });
      }
      if (
        url.pathname === '/api/v1/self-service/deployment-requests/4' &&
        method === 'PATCH'
      ) {
        return jsonResponse({ ...PENDING_REQUEST, status: 'approved', decided_by: 'admin' });
      }
      throw new Error(`Unexpected request: ${method} ${url.pathname}`);
    });

  renderSelfService();
  await screen.findByText('api_green');

  fireEvent.click(screen.getByRole('button', { name: 'Approve' }));
  const dialog = screen.getByRole('dialog');
  expect(
    within(dialog).getByText(/This records the decision; it does not deploy\./),
  ).toBeInTheDocument();
  fireEvent.click(within(dialog).getByRole('button', { name: 'Approve' }));

  await waitFor(() => {
    const patchCall = fetchMock.mock.calls.find(([, init]) => init?.method === 'PATCH');
    expect(patchCall).toBeDefined();
    expect(JSON.parse(String(patchCall![1]!.body))).toEqual({ status: 'approved' });
  });
});

test('shows a notice when Jenkins is not reachable', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(
    jsonResponse({
      ...SUMMARY,
      pipelines: { available: false, jobs: [] },
    }),
  );

  renderSelfService();

  expect(
    await screen.findByText('Jenkins is not reachable right now.'),
  ).toBeInTheDocument();
});


test('blocks deployment requests when host resources are exhausted', async () => {
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const url = new URL(String(input), 'http://localhost');
    if (url.pathname === '/api/v1/self-service') return jsonResponse(SUMMARY);
    if (url.pathname === '/api/v1/intelligence/resources') {
      return jsonResponse({
        ...RESOURCES,
        level: 'blocked',
        can_schedule: false,
        reasons: ['disk usage 95% >= 90%'],
      });
    }
    throw new Error(`Unexpected request: ${url.pathname}`);
  });

  renderSelfService();

  expect(await screen.findByText('disk usage 95% >= 90%')).toBeInTheDocument();
  expect(screen.getByText('Scheduling blocked')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Submit request' })).toBeDisabled();
});
