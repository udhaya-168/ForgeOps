import { render, screen } from '@testing-library/react';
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

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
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
  const fetchMock = vi
    .spyOn(globalThis, 'fetch')
    .mockResolvedValue(jsonResponse(IMAGES));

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
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(
    jsonResponse({ detail: 'Podman unavailable: ConnectError' }, 502),
  );

  renderRegistry();

  expect(
    await screen.findByText('Podman unavailable: ConnectError'),
  ).toBeInTheDocument();
});

test('shows an empty state when no local images exist', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(jsonResponse([]));

  renderRegistry();

  expect(await screen.findByText('No local images')).toBeInTheDocument();
});
