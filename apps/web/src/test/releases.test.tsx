import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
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

const EMPTY_HISTORY = {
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
};

const VIEWER_STATUS = {
  enabled: true,
  busy: false,
  role: 'viewer',
  deploy_script_available: true,
  rollback_script_available: true,
  can_deploy: false,
  can_rollback: false,
};

const DEVELOPER_STATUS = {
  enabled: true,
  busy: false,
  role: 'developer',
  deploy_script_available: true,
  rollback_script_available: true,
  can_deploy: true,
  can_rollback: true,
};

const DISABLED_STATUS = {
  enabled: false,
  busy: false,
  role: 'developer',
  deploy_script_available: true,
  rollback_script_available: true,
  can_deploy: false,
  can_rollback: false,
};

const ACTION_SUCCESS = {
  action: 'deploy',
  outcome: 'success',
  exit_code: 0,
  duration_ms: 42,
  target: 'v1.2.3',
  detail: 'Deploy script completed',
};

const ROLLBACK_SUCCESS = {
  action: 'rollback',
  outcome: 'success',
  exit_code: 0,
  duration_ms: 12,
  target: 'standby',
  detail: 'Rollback script completed',
};

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

type MockOptions = {
  history?: unknown;
  status?: unknown;
  deploy?: () => Response;
  rollback?: () => Response;
  passports?: unknown;
};

const PASSPORT = {
  id: 1,
  version: 'v0.3.0',
  project_id: null,
  project_name: null,
  commit_sha: 'abc123def456',
  image: 'localhost/forgeops-task-api:0.3.0',
  notes: '',
  created_by: 'admin',
  created_at: '2026-12-20T00:00:00+00:00',
  updated_at: '2026-12-20T00:00:00+00:00',
  evidence: [
    {
      kind: 'build',
      status: 'present',
      reference: 'jenkins-42',
      detail: null,
      recorded_by: 'admin',
      recorded_at: '2026-12-20T00:00:00+00:00',
    },
  ],
  present: 1,
  required: 10,
  missing: [
    'commit',
    'tests',
    'security_scan',
    'sbom',
    'image',
    'signature',
    'approval',
    'deployment',
    'health_verification',
  ],
};

function mockApi({
  history = HISTORY,
  status = VIEWER_STATUS,
  deploy,
  rollback,
  passports = [],
}: MockOptions = {}) {
  return vi
    .spyOn(globalThis, 'fetch')
    .mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method ?? 'GET';
      if (url === '/api/v1/releases' && method === 'GET') {
        return jsonResponse(history);
      }
      if (url === '/api/v1/releases/actions' && method === 'GET') {
        return jsonResponse(status);
      }
      if (url === '/api/v1/releases/passports?limit=20' && method === 'GET') {
        return jsonResponse(passports);
      }
      if (url === '/api/v1/releases/passports' && method === 'POST') {
        const body = JSON.parse(String(init?.body));
        return jsonResponse({ ...PASSPORT, id: 2, version: body.version }, 201);
      }
      if (url.startsWith('/api/v1/releases/passports/') && url.includes('/evidence/') && method === 'PUT') {
        return jsonResponse({ ...PASSPORT, present: 2 });
      }
      if (url === '/api/v1/releases/deploy' && method === 'POST') {
        return deploy ? deploy() : jsonResponse(ACTION_SUCCESS);
      }
      if (url === '/api/v1/releases/rollback' && method === 'POST') {
        return rollback ? rollback() : jsonResponse(ROLLBACK_SUCCESS);
      }
      throw new Error(`Unexpected request: ${method} ${url}`);
    });
}

function renderPath(path: string) {
  setToken('test-token');
  return render(
    <ThemeProvider>
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </ThemeProvider>,
  );
}

function postCalls(fetchMock: ReturnType<typeof mockApi>, url: string) {
  return fetchMock.mock.calls.filter(
    ([input, init]) =>
      String(input) === url && (init?.method ?? 'GET') === 'POST',
  );
}

beforeEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

test('renders deployments with current routing and deploy history', async () => {
  const fetchMock = mockApi();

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
  expect(screen.getByText(/Developer or admin role is required/)).toBeInTheDocument();
  expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/releases');
});

test('renders release history with both deploy and rollback events', async () => {
  mockApi();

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
  mockApi();

  renderPath('/rollback');

  expect(
    screen.getByRole('heading', { name: 'Rollback' }),
  ).toBeInTheDocument();
  expect(await screen.findByText('api_blue :3010')).toBeInTheDocument();
  expect(screen.getByText('restored previous backend')).toBeInTheDocument();
  expect(screen.queryByText('initial rollout')).not.toBeInTheDocument();
});

test('shows an empty release state when no history is recorded', async () => {
  mockApi({ history: EMPTY_HISTORY });

  renderPath('/releases');

  expect(await screen.findByText('No release events')).toBeInTheDocument();
  expect(screen.getByText('log missing')).toBeInTheDocument();
});

test('hides guarded deploy control for viewers and explains why', async () => {
  mockApi({ status: VIEWER_STATUS });

  renderPath('/deployments');

  expect(await screen.findByText(/Developer or admin role is required/)).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Deploy' })).not.toBeInTheDocument();
});

test('explains when guarded actions are disabled in this runtime', async () => {
  mockApi({ status: DISABLED_STATUS });

  renderPath('/deployments');

  expect(
    await screen.findByText(/Guarded release actions are disabled/),
  ).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Deploy' })).not.toBeInTheDocument();
});

test('deploys a version only after explicit confirmation', async () => {
  const fetchMock = mockApi({ status: DEVELOPER_STATUS });

  renderPath('/deployments');

  const deployButton = await screen.findByRole('button', { name: 'Deploy' });
  fireEvent.click(deployButton);

  const dialog = screen.getByRole('dialog');
  const confirmButton = within(dialog).getByRole('button', { name: 'Deploy' });
  expect(confirmButton).toBeDisabled();

  fireEvent.change(within(dialog).getByLabelText('Image version (optional)'), {
    target: { value: 'v1.2.3' },
  });
  fireEvent.click(
    within(dialog).getByRole('checkbox', {
      name: 'I understand this builds and promotes a new API image.',
    }),
  );
  expect(confirmButton).toBeEnabled();
  fireEvent.click(confirmButton);

  expect(
    await screen.findByText('Deployment succeeded: Deploy script completed'),
  ).toBeInTheDocument();
  const calls = postCalls(fetchMock, '/api/v1/releases/deploy');
  expect(calls).toHaveLength(1);
  expect(JSON.parse(calls[0][1]?.body as string)).toEqual({
    confirm: true,
    version: 'v1.2.3',
  });
  await waitFor(() => {
    const historyCalls = fetchMock.mock.calls.filter(
      ([input]) => String(input) === '/api/v1/releases',
    );
    expect(historyCalls.length).toBeGreaterThanOrEqual(2);
  });
});

test('keeps confirmation disabled for an invalid image version', async () => {
  mockApi({ status: DEVELOPER_STATUS });

  renderPath('/deployments');

  fireEvent.click(await screen.findByRole('button', { name: 'Deploy' }));
  const dialog = screen.getByRole('dialog');
  fireEvent.change(within(dialog).getByLabelText('Image version (optional)'), {
    target: { value: 'bad version' },
  });
  fireEvent.click(
    within(dialog).getByRole('checkbox', {
      name: 'I understand this builds and promotes a new API image.',
    }),
  );

  expect(within(dialog).getByRole('button', { name: 'Deploy' })).toBeDisabled();
  expect(
    within(dialog).getByText(/start with a letter or digit/),
  ).toBeInTheDocument();
});

test('shows a failed deploy outcome and reloads history', async () => {
  const fetchMock = mockApi({
    status: DEVELOPER_STATUS,
    deploy: () =>
      jsonResponse({
        ...ACTION_SUCCESS,
        outcome: 'failure',
        exit_code: 1,
        detail: 'Deploy script failed with exit code 1',
      }),
  });

  renderPath('/deployments');

  fireEvent.click(await screen.findByRole('button', { name: 'Deploy' }));
  const dialog = screen.getByRole('dialog');
  fireEvent.click(
    within(dialog).getByRole('checkbox', {
      name: 'I understand this builds and promotes a new API image.',
    }),
  );
  fireEvent.click(within(dialog).getByRole('button', { name: 'Deploy' }));

  expect(
    await screen.findByText(
      'Deployment failed: Deploy script failed with exit code 1',
    ),
  ).toBeInTheDocument();
  expect(
    JSON.parse(postCalls(fetchMock, '/api/v1/releases/deploy')[0][1]?.body as string),
  ).toEqual({ confirm: true });
});

test('keeps the deploy dialog open when the API rejects the action', async () => {
  mockApi({
    status: DEVELOPER_STATUS,
    deploy: () =>
      jsonResponse({ detail: 'Another release action is already in progress' }, 409),
  });

  renderPath('/deployments');

  fireEvent.click(await screen.findByRole('button', { name: 'Deploy' }));
  const dialog = screen.getByRole('dialog');
  fireEvent.click(
    within(dialog).getByRole('checkbox', {
      name: 'I understand this builds and promotes a new API image.',
    }),
  );
  fireEvent.click(within(dialog).getByRole('button', { name: 'Deploy' }));

  expect(
    await within(dialog).findByText(
      'Another release action is already in progress',
    ),
  ).toBeInTheDocument();
  expect(screen.getByRole('dialog')).toBeInTheDocument();
});

test('rolls back only after explicit confirmation', async () => {
  const fetchMock = mockApi({ status: DEVELOPER_STATUS });

  renderPath('/rollback');

  fireEvent.click(await screen.findByRole('button', { name: 'Rollback' }));
  const dialog = screen.getByRole('dialog');
  const confirmButton = within(dialog).getByRole('button', { name: 'Rollback' });
  expect(confirmButton).toBeDisabled();

  fireEvent.click(
    within(dialog).getByRole('checkbox', {
      name: 'I understand this switches live traffic to the standby backend.',
    }),
  );
  expect(confirmButton).toBeEnabled();
  fireEvent.click(confirmButton);

  expect(
    await screen.findByText('Rollback succeeded: Rollback script completed'),
  ).toBeInTheDocument();
  const calls = postCalls(fetchMock, '/api/v1/releases/rollback');
  expect(calls).toHaveLength(1);
  expect(JSON.parse(calls[0][1]?.body as string)).toEqual({ confirm: true });
});

test('hides rollback control for viewers', async () => {
  mockApi({ status: VIEWER_STATUS });

  renderPath('/rollback');

  expect(
    await screen.findByText(/Developer or admin role is required/),
  ).toBeInTheDocument();
  expect(
    screen.queryByRole('button', { name: 'Rollback' }),
  ).not.toBeInTheDocument();
});


test('lists release passports with evidence completeness', async () => {
  mockApi({ passports: [PASSPORT] });

  renderPath('/releases');

  expect(await screen.findByText('v0.3.0')).toBeInTheDocument();
  expect(screen.getByText('1/10')).toBeInTheDocument();
  expect(screen.getByText('abc123def456')).toBeInTheDocument();
});

test('creates a release passport', async () => {
  const fetchMock = mockApi();

  renderPath('/releases');
  fireEvent.click(await screen.findByRole('button', { name: 'New passport' }));
  fireEvent.change(screen.getByLabelText('Version'), {
    target: { value: 'v0.4.0' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Create passport' }));

  expect(await screen.findByText('Passport v0.4.0 created.')).toBeInTheDocument();
  const postCall = fetchMock.mock.calls.find(
    ([url, init]) => String(url) === '/api/v1/releases/passports' && init?.method === 'POST',
  );
  expect(JSON.parse(String(postCall![1]!.body))).toEqual({ version: 'v0.4.0' });
});

test('records evidence from the passport detail', async () => {
  const fetchMock = mockApi({ passports: [PASSPORT] });

  renderPath('/releases');
  fireEvent.click(await screen.findByRole('button', { name: 'View' }));
  fireEvent.change(screen.getByLabelText('Evidence kind'), {
    target: { value: 'tests' },
  });
  fireEvent.change(screen.getByLabelText('Reference'), {
    target: { value: 'junit-1' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Record evidence' }));

  await waitFor(() => {
    const putCall = fetchMock.mock.calls.find(
      ([url, init]) =>
        String(url).endsWith('/evidence/tests') && init?.method === 'PUT',
    );
    expect(putCall).toBeDefined();
    expect(JSON.parse(String(putCall![1]!.body))).toEqual({
      status: 'present',
      reference: 'junit-1',
      detail: '',
    });
  });
});
