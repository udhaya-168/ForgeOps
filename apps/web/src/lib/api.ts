export type ApiError = { status: number; message: string };

export const TOKEN_KEY = 'forgeops.token';
export const AUTH_EXPIRED_EVENT = 'forgeops:auth-expired';

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

export function notifyUnauthorized(): void {
  clearToken();
  window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));
}

export async function apiGet<T>(path: string): Promise<T> {
  const token = getToken();
  const response = await fetch(path, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    credentials: 'same-origin',
  });
  if (response.status === 401) {
    notifyUnauthorized();
    const err: ApiError = { status: 401, message: 'Not authenticated' };
    throw err;
  }
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      message = body?.detail || body?.error?.message || message;
    } catch {
      /* ignore */
    }
    const err: ApiError = { status: response.status, message };
    throw err;
  }
  return (await response.json()) as T;
}
