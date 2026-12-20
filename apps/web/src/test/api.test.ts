import { vi } from 'vitest';
import { apiGet, AUTH_EXPIRED_EVENT, getToken, setToken } from '../lib/api';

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
