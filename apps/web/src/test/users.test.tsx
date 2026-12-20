import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';
import { App } from '../App';
import { setToken } from '../lib/api';
import { ThemeProvider } from '../theme/ThemeProvider';

const USERS = [
  {
    id: 1,
    username: 'admin',
    role: 'admin',
    is_active: true,
    created_at: '2026-12-20T05:00:00+00:00',
    last_login_at: '2026-12-20T06:00:00+00:00',
  },
  {
    id: 2,
    username: 'alice',
    role: 'viewer',
    is_active: false,
    created_at: '2026-12-20T05:10:00+00:00',
    last_login_at: null,
  },
];

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

function renderUsers() {
  setToken('test-token');
  return render(
    <ThemeProvider>
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={['/users']}>
        <App />
      </MemoryRouter>
    </ThemeProvider>,
  );
}

beforeEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

test('renders users with role controls and account status', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(jsonResponse(USERS));

  renderUsers();

  expect(await screen.findByText('admin', { selector: 'strong' })).toBeInTheDocument();
  expect(screen.getByText('alice')).toBeInTheDocument();
  expect(screen.getByText('active')).toBeInTheDocument();
  expect(screen.getByText('inactive')).toBeInTheDocument();
  expect(screen.getByLabelText('Role for alice')).toHaveValue('viewer');
  expect(screen.getByLabelText('Role for admin')).toHaveValue('admin');
});

test('creates a user through the modal and updates the table', async () => {
  const created = {
    id: 3,
    username: 'carol',
    role: 'developer',
    is_active: true,
    created_at: '2026-12-20T06:30:00+00:00',
    last_login_at: null,
  };
  const fetchMock = vi
    .spyOn(globalThis, 'fetch')
    .mockResolvedValueOnce(jsonResponse(USERS))
    .mockResolvedValueOnce(jsonResponse(created, 201));

  renderUsers();
  await screen.findByText('alice');

  fireEvent.click(screen.getByRole('button', { name: 'Create user' }));
  const dialog = screen.getByRole('dialog');
  fireEvent.change(within(dialog).getByLabelText('Username'), {
    target: { value: 'carol' },
  });
  fireEvent.change(within(dialog).getByLabelText('Temporary password'), {
    target: { value: 'carol-strong-password' },
  });
  fireEvent.change(within(dialog).getByLabelText('Role'), {
    target: { value: 'developer' },
  });
  fireEvent.click(within(dialog).getByRole('button', { name: 'Create user' }));

  expect(await screen.findByText('carol')).toBeInTheDocument();
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
  const [path, init] = fetchMock.mock.calls[1];
  expect(path).toBe('/api/v1/users');
  expect(init?.method).toBe('POST');
  expect(JSON.parse(init?.body as string)).toEqual({
    username: 'carol',
    password: 'carol-strong-password',
    role: 'developer',
    is_active: true,
  });
  expect(screen.getByRole('status')).toHaveTextContent('Created user carol');
});

test('changes a user role with PATCH', async () => {
  const updated = { ...USERS[1], role: 'developer' };
  const fetchMock = vi
    .spyOn(globalThis, 'fetch')
    .mockResolvedValueOnce(jsonResponse(USERS))
    .mockResolvedValueOnce(jsonResponse(updated));

  renderUsers();
  await screen.findByText('alice');

  fireEvent.change(screen.getByLabelText('Role for alice'), {
    target: { value: 'developer' },
  });

  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
  const [path, init] = fetchMock.mock.calls[1];
  expect(path).toBe('/api/v1/users/2');
  expect(init?.method).toBe('PATCH');
  expect(JSON.parse(init?.body as string)).toEqual({ role: 'developer' });
  expect(screen.getByLabelText('Role for alice')).toHaveValue('developer');
  expect(screen.getByRole('status')).toHaveTextContent('alice role changed to developer');
});

test('resets a user password through the modal', async () => {
  const fetchMock = vi
    .spyOn(globalThis, 'fetch')
    .mockResolvedValueOnce(jsonResponse(USERS))
    .mockResolvedValueOnce(jsonResponse(USERS[1]));

  renderUsers();
  await screen.findByText('alice');

  const row = screen.getByText('alice').closest('tr') as HTMLElement;
  fireEvent.click(within(row).getByRole('button', { name: 'Reset password' }));
  const dialog = screen.getByRole('dialog');
  fireEvent.change(within(dialog).getByLabelText('New password'), {
    target: { value: 'brand-new-password' },
  });
  fireEvent.click(within(dialog).getByRole('button', { name: 'Reset password' }));

  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
  const [path, init] = fetchMock.mock.calls[1];
  expect(path).toBe('/api/v1/users/2');
  expect(init?.method).toBe('PATCH');
  expect(JSON.parse(init?.body as string)).toEqual({
    password: 'brand-new-password',
  });
  expect(await screen.findByRole('status')).toHaveTextContent(
    'Password reset for alice',
  );
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
});

test('requires confirmation before deactivating a user', async () => {
  const updated = { ...USERS[0], is_active: false };
  const fetchMock = vi
    .spyOn(globalThis, 'fetch')
    .mockResolvedValueOnce(jsonResponse(USERS))
    .mockResolvedValueOnce(jsonResponse(updated));

  renderUsers();
  await screen.findByText('admin', { selector: 'strong' });

  const row = screen.getByText('admin', { selector: 'strong' }).closest('tr') as HTMLElement;
  fireEvent.click(within(row).getByRole('button', { name: 'Deactivate' }));
  const dialog = screen.getByRole('dialog');
  expect(dialog).toHaveTextContent(
    'Deactivate admin? They will lose access immediately.',
  );
  expect(fetchMock).toHaveBeenCalledTimes(1);

  fireEvent.click(within(dialog).getByRole('button', { name: 'Deactivate' }));

  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
  const [path, init] = fetchMock.mock.calls[1];
  expect(path).toBe('/api/v1/users/1');
  expect(init?.method).toBe('PATCH');
  expect(JSON.parse(init?.body as string)).toEqual({ is_active: false });
  expect(await screen.findByRole('status')).toHaveTextContent(
    'Deactivated user admin',
  );
});
