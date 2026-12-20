import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';
import { App } from '../App';
import { setToken } from '../lib/api';
import { ThemeProvider } from '../theme/ThemeProvider';

const IMAGES = [
  {
    id: 'abc123def456',
    tags: ['localhost/forgeops-task-api:0.1.0'],
    created: 1766140000,
    size_bytes: 157286400,
    containers: 2,
    in_use: true,
  },
  {
    id: 'def789012345',
    tags: [],
    created: null,
    size_bytes: 1048576,
    containers: 0,
    in_use: false,
  },
];

const MANIFEST = {
  repository: 'forgeops/task-api',
  tag: 'ci-1',
  digest: 'sha256:aaa',
  media_type: 'application/vnd.docker.distribution.manifest.v2+json',
  size_bytes: 2048,
  layers: 2,
  layer_bytes: 150,
  created: '2026-12-20T00:00:00Z',
};

const CLEANUP = {
  proposed: [
    {
      repository: 'forgeops/task-api',
      tag: 'ci-1',
      digest: 'sha256:old',
      size_bytes: 1024,
      created: '2026-12-19T00:00:00Z',
      newer_tag: 'ci-2',
      reason: 'superseded by a newer tag and not referenced by a local image',
    },
  ],
  scanned_repositories: 1,
  images_available: false,
  note: 'Proposals only. Nothing is deleted automatically.',
};

const EMPTY_CLEANUP = {
  proposed: [],
  scanned_repositories: 0,
  images_available: false,
  note: 'Proposals only. Nothing is deleted automatically.',
};

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

function mockRegistry(routes: Record<string, unknown> = {}) {
  const table: Record<string, unknown> = {
    '/api/v1/registry/images': IMAGES,
    '/api/v1/registry/repositories': [],
    '/api/v1/registry/cleanup-proposals': EMPTY_CLEANUP,
    ...routes,
  };
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const url = new URL(String(input), 'http://localhost');
    if (!(url.pathname in table)) {
      throw new Error(`Unexpected request: ${url.pathname}`);
    }
    return jsonResponse(table[url.pathname]);
  });
}

function renderRegistry() {
  setToken('test-token');
  return render(
    <ThemeProvider>
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={['/registry']}>
        <App />
      </MemoryRouter>
    </ThemeProvider>,
  );
}

beforeEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

test('renders the local image inventory with usage and sizes', async () => {
  const fetchMock = mockRegistry();

  renderRegistry();

  expect(
    screen.getByRole('heading', { name: 'Registry' }),
  ).toBeInTheDocument();
  expect(
    await screen.findByText('localhost/forgeops-task-api:0.1.0'),
  ).toBeInTheDocument();
  expect(screen.getByText('abc123def456')).toBeInTheDocument();
  expect(screen.getByText('150.0 MiB')).toBeInTheDocument();
  expect(screen.getByText('1.0 MiB')).toBeInTheDocument();
  expect(screen.getByText('in use (2)')).toBeInTheDocument();
  expect(screen.getByText('unused')).toBeInTheDocument();
  expect(fetchMock).toHaveBeenCalledWith(
    '/api/v1/registry/images',
    expect.objectContaining({ method: 'GET' }),
  );
});

test('shows the Podman error message when the image API fails', async () => {
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const url = new URL(String(input), 'http://localhost');
    if (url.pathname === '/api/v1/registry/images') {
      return jsonResponse({ detail: 'Podman unavailable: ConnectError' }, 502);
    }
    if (url.pathname === '/api/v1/registry/repositories') return jsonResponse([]);
    if (url.pathname === '/api/v1/registry/cleanup-proposals') {
      return jsonResponse(EMPTY_CLEANUP);
    }
    throw new Error(`Unexpected request: ${url.pathname}`);
  });

  renderRegistry();

  expect(
    await screen.findByText('Podman unavailable: ConnectError'),
  ).toBeInTheDocument();
});

test('shows an empty state when no local images exist', async () => {
  mockRegistry({ '/api/v1/registry/images': [] });

  renderRegistry();

  expect(await screen.findByText('No local images')).toBeInTheDocument();
});

test('loads registry tags and manifest metadata for a repository', async () => {
  mockRegistry({
    '/api/v1/registry/repositories': ['forgeops/task-api'],
    '/api/v1/registry/repositories/forgeops/task-api/tags': {
      repository: 'forgeops/task-api',
      tags: ['ci-1', 'ci-2'],
    },
    '/api/v1/registry/repositories/forgeops/task-api/tags/ci-1': MANIFEST,
  });

  renderRegistry();
  await screen.findByText('Local OCI registry');

  fireEvent.change(await screen.findByLabelText('Repository'), {
    target: { value: 'forgeops/task-api' },
  });

  expect(await screen.findByText('sha256:aaa')).toBeInTheDocument();
  expect(
    screen.getByText('application/vnd.docker.distribution.manifest.v2+json'),
  ).toBeInTheDocument();
  expect(screen.getByText(/2\.0 KiB \(2 layers,/)).toBeInTheDocument();
  expect(screen.getByText('2026-12-20T00:00:00Z')).toBeInTheDocument();
});

test('promotes a manifest to a target repository and tag', async () => {
  const fetchMock = mockRegistry({
    '/api/v1/registry/repositories': ['forgeops/task-api'],
    '/api/v1/registry/repositories/forgeops/task-api/tags': {
      repository: 'forgeops/task-api',
      tags: ['ci-1'],
    },
    '/api/v1/registry/repositories/forgeops/task-api/tags/ci-1': MANIFEST,
    '/api/v1/registry/promotions': {
      source: 'forgeops/task-api:ci-1',
      target: 'forgeops/prod-api:stable',
      digest: 'sha256:aaa',
    },
  });

  renderRegistry();
  fireEvent.change(await screen.findByLabelText('Repository'), {
    target: { value: 'forgeops/task-api' },
  });
  await screen.findByText('sha256:aaa');

  fireEvent.change(screen.getByLabelText('Target repository'), {
    target: { value: 'forgeops/prod-api' },
  });
  fireEvent.change(screen.getByLabelText('Target tag'), {
    target: { value: 'stable' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Promote manifest' }));

  expect(
    await screen.findByText('Promoted forgeops/task-api:ci-1 to forgeops/prod-api:stable.'),
  ).toBeInTheDocument();

  await waitFor(() => {
    const postCall = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST');
    expect(postCall).toBeDefined();
    expect(JSON.parse(String(postCall![1]!.body))).toEqual({
      source_repository: 'forgeops/task-api',
      source_tag: 'ci-1',
      target_repository: 'forgeops/prod-api',
      target_tag: 'stable',
      overwrite: false,
    });
  });
});

test('lists cleanup proposals without any delete control', async () => {
  mockRegistry({ '/api/v1/registry/cleanup-proposals': CLEANUP });

  renderRegistry();

  expect(await screen.findByText('ci-1')).toBeInTheDocument();
  expect(screen.getByText('ci-2')).toBeInTheDocument();
  expect(
    screen.getByText('superseded by a newer tag and not referenced by a local image'),
  ).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: /delete/i })).not.toBeInTheDocument();
});
