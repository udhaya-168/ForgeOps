import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';
import { App } from '../App';
import { setToken } from '../lib/api';
import { ThemeProvider } from '../theme/ThemeProvider';

const INVENTORY = {
  available: true,
  total: 2,
  runs: [
    {
      id: '20261219T215424',
      created_at: '2026-12-19T21:54:24',
      status: 'complete',
      manifest_present: true,
      checksums_present: true,
      quiesce: true,
      git_branch: 'main',
      git_commit: '8dcbde9271cd',
      file_count: 3,
      size_bytes: 157286400,
      files: [
        'SHA256SUMS',
        'manifest.txt',
        'postgres-forgeops.sql.gz',
      ],
    },
    {
      id: '20261218T100000',
      created_at: '2026-12-18T10:00:00',
      status: 'partial',
      manifest_present: false,
      checksums_present: true,
      quiesce: false,
      git_branch: null,
      git_commit: null,
      file_count: 1,
      size_bytes: 1048576,
      files: ['partial.txt'],
    },
  ],
};

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

const RESTIC_STATUS = {
  available: false,
  repository_configured: false,
  password_file_configured: false,
  snapshots: [],
  error: 'restic is not installed',
};

function mockBackup(
  inventory: unknown,
  inventoryStatus = 200,
  resticStatus: unknown = RESTIC_STATUS,
  runs: unknown = [],
) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const url = new URL(String(input), 'http://localhost');
    const method = init?.method ?? 'GET';
    if (url.pathname === '/api/v1/backup/runs') {
      return jsonResponse(inventory, inventoryStatus);
    }
    if (url.pathname === '/api/v1/backup/restic/status') {
      return jsonResponse(resticStatus);
    }
    if (url.pathname === '/api/v1/backup/restic/runs' && method === 'GET') {
      return jsonResponse(runs);
    }
    if (url.pathname.startsWith('/api/v1/backup/restic/') && method === 'POST') {
      return jsonResponse({ ok: true, detail: 'stub result' });
    }
    throw new Error(`Unexpected request: ${method} ${url.pathname}`);
  });
}

function renderBackup() {
  setToken('test-token');
  return render(
    <ThemeProvider>
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={['/backup']}>
        <App />
      </MemoryRouter>
    </ThemeProvider>,
  );
}

beforeEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

test('renders backup runs with status, git metadata and file summaries', async () => {
  const fetchMock = mockBackup(INVENTORY);

  renderBackup();

  expect(
    screen.getByRole('heading', { name: 'Backup & Recovery' }),
  ).toBeInTheDocument();
  expect(await screen.findByText('backup root available')).toBeInTheDocument();
  expect(screen.getByText('main @ 8dcbde9271cd')).toBeInTheDocument();
  expect(screen.getByText('3 files · 150.0 MiB')).toBeInTheDocument();
  expect(
    screen.getByText('SHA256SUMS, manifest.txt, postgres-forgeops.sql.gz'),
  ).toBeInTheDocument();
  expect(screen.getByText('partial.txt')).toBeInTheDocument();
  expect(screen.getByText('1 files · 1.0 MiB')).toBeInTheDocument();
  expect(screen.getAllByText('complete').length).toBeGreaterThan(0);
  expect(screen.getAllByText('partial').length).toBeGreaterThan(0);
  expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/backup/runs');
});

test('shows an empty state when no backup runs exist', async () => {
  mockBackup({ available: true, total: 0, runs: [] });

  renderBackup();

  expect(await screen.findByText('No backup runs')).toBeInTheDocument();
  expect(screen.getByText('no runs')).toBeInTheDocument();
});

test('shows an unavailable state when the backup root is missing', async () => {
  mockBackup({ available: false, total: 0, runs: [] });

  renderBackup();

  expect(
    await screen.findByText('Backup directory unavailable'),
  ).toBeInTheDocument();
  expect(screen.getByText('backup root missing')).toBeInTheDocument();
});

test('shows the API error when backup inventory fails', async () => {
  mockBackup({ detail: 'Backup data unavailable: PermissionError' }, 503);

  renderBackup();

  expect(
    await screen.findByText('Backup data unavailable: PermissionError'),
  ).toBeInTheDocument();
});


test('renders restic status, snapshots and run history', async () => {
  mockBackup(
    INVENTORY,
    200,
    {
      available: true,
      repository_configured: true,
      password_file_configured: true,
      snapshots: [
        {
          id: 'abc123',
          short_id: 'abc123',
          time: '2026-12-20T00:00:00Z',
          paths: ['/data'],
          hostname: 'host',
          tags: [],
        },
      ],
      error: null,
    },
    [
      {
        id: 1,
        kind: 'backup',
        snapshot_id: null,
        target: '/data',
        outcome: 'success',
        detail: 'snapshot saved',
        actor: 'admin',
        created_at: '2026-12-20T00:00:00+00:00',
      },
    ],
  );

  renderBackup();

  expect(await screen.findByText('restic available')).toBeInTheDocument();
  expect(screen.getByText('abc123')).toBeInTheDocument();
  expect(screen.getByText('snapshot saved')).toBeInTheDocument();
});

test('restores a snapshot only after explicit confirmation', async () => {
  const fetchMock = mockBackup(INVENTORY);
  renderBackup();
  await screen.findByText('backup root available');

  fireEvent.change(screen.getByLabelText('Snapshot ID'), {
    target: { value: 'abc123' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Restore snapshot' }));

  expect(
    screen.getByText(/Restore abc123 into drill\?/),
  ).toBeInTheDocument();
  const postBefore = fetchMock.mock.calls.filter(
    ([url]) => String(url) === '/api/v1/backup/restic/restore',
  );
  expect(postBefore).toHaveLength(0);

  fireEvent.click(
    within(screen.getByRole('dialog')).getByRole('button', { name: 'Restore' }),
  );

  await waitFor(() => {
    const restoreCall = fetchMock.mock.calls.find(
      ([url, init]) =>
        String(url) === '/api/v1/backup/restic/restore' && init?.method === 'POST',
    );
    expect(restoreCall).toBeDefined();
    expect(JSON.parse(String(restoreCall![1]!.body))).toEqual({
      snapshot_id: 'abc123',
      target: 'drill',
      confirm: true,
    });
  });
});
