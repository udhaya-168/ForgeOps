import { vi } from 'vitest';
import { apiGet, apiPatch, apiPost, AUTH_EXPIRED_EVENT, getToken, setToken } from '../lib/api';

beforeEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

test('401 clears the stored token and emits the auth-expired event', async () => {
  setToken('expired-token');
  const listener = vi.fn();
  window.addEventListener(AUTH_EXPIRED_EVENT, listener);
  vi.spyOn(globalThis, 'fetch').mockResolvedValue({
    ok: false,
    status: 401,
  } as Response);

  await expect(apiGet('/api/v1/summary')).rejects.toMatchObject({ status: 401 });
  expect(getToken()).toBeNull();
  expect(listener).toHaveBeenCalledTimes(1);

  window.removeEventListener(AUTH_EXPIRED_EVENT, listener);
});

test('401 from fetch without a stored token still rejects normally', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue({
    ok: false,
    status: 401,
  } as Response);

  await expect(apiGet('/api/v1/summary')).rejects.toMatchObject({
    status: 401,
    message: 'Not authenticated',
  });
});

test('apiPost sends the bearer token and JSON body', async () => {
  setToken('test-token');
  const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue({
    ok: true,
    status: 201,
    json: async () => ({ id: 7, username: 'alice' }),
  } as Response);

  const result = await apiPost('/api/v1/users', {
    username: 'alice',
    role: 'viewer',
  });

  expect(result).toEqual({ id: 7, username: 'alice' });
  expect(fetchMock).toHaveBeenCalledWith('/api/v1/users', {
    method: 'POST',
    headers: {
      Authorization: 'Bearer test-token',
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ username: 'alice', role: 'viewer' }),
    credentials: 'same-origin',
  });
});

test('apiPatch surfaces FastAPI validation error messages', async () => {
  setToken('test-token');
  const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue({
    ok: false,
    status: 422,
    json: async () => ({
      detail: [{ msg: 'String should have at least 12 characters' }],
    }),
  } as Response);

  await expect(
    apiPatch('/api/v1/users/7', { password: 'short' }),
  ).rejects.toMatchObject({
    status: 422,
    message: 'String should have at least 12 characters',
  });
  expect(fetchMock).toHaveBeenCalledWith(
    '/api/v1/users/7',
    expect.objectContaining({ method: 'PATCH' }),
  );
});
