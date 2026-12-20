import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';
import { App } from '../App';
import { setToken } from '../lib/api';
import { ThemeProvider } from '../theme/ThemeProvider';

const PROJECT = {
  id: 1,
  name: 'ForgeOps Platform',
  slug: 'forgeops-platform',
  description: 'Self-hosted engineering platform',
  repository_url: 'https://github.com/udhaya-168/ForgeOps.git',
  default_branch: 'main',
  environment: 'local',
  owner: 'platform-team',
  build_config: 'npm run build',
  deploy_config: 'scripts/deploy.sh',
  is_archived: false,
  health: 'configured',
  created_at: '2026-12-20T00:00:00+00:00',
  updated_at: '2026-12-20T00:00:00+00:00',
};

const HISTORY = [
  {
    id: 2,
    created_at: '2026-12-20T00:00:00+00:00',
    actor: 'admin',
    action: 'project.create',
    target: 'forgeops-platform',
    outcome: 'success',
    detail: 'environment=local',
    client_ip: '127.0.0.1',
  },
];

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

function renderProjects() {
  setToken('test-token');
  return render(
    <ThemeProvider>
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={['/projects']}>
        <App />
      </MemoryRouter>
    </ThemeProvider>,
  );
}

beforeEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

test('renders registered projects with health and owner', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(jsonResponse([PROJECT]));

  renderProjects();

  expect(await screen.findByText('ForgeOps Platform')).toBeInTheDocument();
  expect(screen.getByText('forgeops-platform')).toBeInTheDocument();
  expect(screen.getByText('platform-team')).toBeInTheDocument();
  expect(screen.getByText('configured')).toBeInTheDocument();
});

test('registers a project through the modal', async () => {
  const fetchMock = vi
    .spyOn(globalThis, 'fetch')
    .mockResolvedValueOnce(jsonResponse([]))
    .mockResolvedValueOnce(jsonResponse(PROJECT, 201))
    .mockResolvedValueOnce(jsonResponse([PROJECT]));

  renderProjects();
  expect(await screen.findByText('No projects yet')).toBeInTheDocument();

  fireEvent.click(screen.getByRole('button', { name: 'Register project' }));
  fireEvent.change(screen.getByLabelText('Name'), {
    target: { value: 'ForgeOps Platform' },
  });
  fireEvent.change(screen.getByLabelText(/Repository URL/), {
    target: { value: PROJECT.repository_url },
  });
  fireEvent.click(
    within(screen.getByRole('dialog')).getByRole('button', { name: 'Register project' }),
  );

  expect(await screen.findByText('Project ForgeOps Platform registered.')).toBeInTheDocument();

  const postCall = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST');
  expect(postCall).toBeDefined();
  expect(JSON.parse(String(postCall![1]!.body))).toMatchObject({
    name: 'ForgeOps Platform',
    repository_url: PROJECT.repository_url,
    default_branch: 'main',
  });
});

test('archives a project only after confirmation', async () => {
  const fetchMock = vi
    .spyOn(globalThis, 'fetch')
    .mockResolvedValueOnce(jsonResponse([PROJECT]))
    .mockResolvedValueOnce(jsonResponse({ ...PROJECT, is_archived: true, health: 'archived' }))
    .mockResolvedValueOnce(jsonResponse([]));

  renderProjects();
  await screen.findByText('ForgeOps Platform');

  fireEvent.click(screen.getByRole('button', { name: 'Archive' }));
  expect(
    screen.getByText(/Archive ForgeOps Platform\?/),
  ).toBeInTheDocument();
  expect(
    fetchMock.mock.calls.some(([, init]) => init?.method === 'PATCH'),
  ).toBe(false);

  fireEvent.click(
    within(screen.getByRole('dialog')).getByRole('button', { name: 'Archive' }),
  );

  await waitFor(() => {
    const patchCall = fetchMock.mock.calls.find(([, init]) => init?.method === 'PATCH');
    expect(patchCall).toBeDefined();
    expect(JSON.parse(String(patchCall![1]!.body))).toEqual({ is_archived: true });
  });
});

test('shows project history from the audit trail', async () => {
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const url = new URL(String(input), 'http://localhost');
    if (url.pathname === '/api/v1/projects') return jsonResponse([PROJECT]);
    if (url.pathname === '/api/v1/projects/1/history') return jsonResponse(HISTORY);
    throw new Error(`Unexpected request: ${url.pathname}`);
  });

  renderProjects();
  await screen.findByText('ForgeOps Platform');

  fireEvent.click(screen.getByRole('button', { name: 'History' }));

  expect(await screen.findByText('project.create')).toBeInTheDocument();
  expect(screen.getByText('environment=local')).toBeInTheDocument();
});

test('shows the API error when projects fail to load', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(
    jsonResponse({ detail: 'Projects unavailable' }, 503),
  );

  renderProjects();

  expect(await screen.findByText('Projects unavailable')).toBeInTheDocument();
});
