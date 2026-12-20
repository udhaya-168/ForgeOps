import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';
import { App } from '../App';
import { setToken } from '../lib/api';
import { ThemeProvider } from '../theme/ThemeProvider';

const EVENTS = [
  {
    id: 2,
    created_at: '2026-12-20T06:05:00+00:00',
    actor: 'admin',
    action: 'user.create',
    target: 'alice',
    outcome: 'failure',
    detail: 'duplicate username',
    client_ip: '127.0.0.1',
  },
  {
    id: 1,
    created_at: '2026-12-20T06:00:00+00:00',
    actor: 'admin',
    action: 'auth.login',
    target: 'admin',
    outcome: 'success',
    detail: 'password login',
    client_ip: '127.0.0.1',
  },
];

function jsonResponse(body: unknown): Response {
  return {
    ok: true,
    status: 200,
    json: async () => body,
  } as Response;
}

function renderAudit() {
  setToken('test-token');
  return render(
    <ThemeProvider>
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={['/audit']}>
        <App />
      </MemoryRouter>
    </ThemeProvider>,
  );
}

beforeEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

test('renders audit events with outcomes and details', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(jsonResponse(EVENTS));

  renderAudit();

  expect(await screen.findByText('auth.login')).toBeInTheDocument();
  expect(screen.getByText('user.create')).toBeInTheDocument();
  expect(screen.getByText('duplicate username')).toBeInTheDocument();
  expect(screen.getByText('failure')).toBeInTheDocument();
  expect(screen.getByText('success')).toBeInTheDocument();
  expect(screen.getAllByText('admin').length).toBeGreaterThan(0);
});

test('filters audit events by action through the API', async () => {
  const fetchMock = vi
    .spyOn(globalThis, 'fetch')
    .mockResolvedValueOnce(jsonResponse(EVENTS))
    .mockResolvedValueOnce(jsonResponse([EVENTS[0]]));

  renderAudit();
  await screen.findByText('auth.login');

  fireEvent.change(screen.getByLabelText('Filter by action'), {
    target: { value: 'user.create' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Apply filter' }));

  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
  expect(fetchMock.mock.calls[1][0]).toBe(
    '/api/v1/audit?limit=100&action=user.create',
  );
  await waitFor(() =>
    expect(screen.queryByText('auth.login')).not.toBeInTheDocument(),
  );
  expect(screen.getByText('user.create')).toBeInTheDocument();
});
