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

function extractErrorMessage(body: unknown, fallback: string): string {
  if (typeof body !== 'object' || body === null) return fallback;

  const detail = (body as { detail?: unknown }).detail;
  if (typeof detail === 'string' && detail.trim()) return detail;
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (typeof item !== 'object' || item === null) return '';
        const msg = (item as { msg?: unknown }).msg;
        return typeof msg === 'string' ? msg : '';
      })
      .filter(Boolean);
    if (messages.length > 0) return messages.join('; ');
  }

  const error = (body as { error?: { message?: unknown } }).error;
  if (typeof error?.message === 'string' && error.message) return error.message;
  return fallback;
}

interface ApiRequestOptions {
  method?: string;
  body?: unknown;
}

async function apiRequest<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (options.body !== undefined) headers['Content-Type'] = 'application/json';

  const response = await fetch(path, {
    method: options.method ?? 'GET',
    headers,
    body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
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
      message = extractErrorMessage(await response.json(), message);
    } catch {
      /* ignore */
    }
    const err: ApiError = { status: response.status, message };
    throw err;
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export function apiGet<T>(path: string): Promise<T> {
  return apiRequest<T>(path);
}

export function apiPost<T>(path: string, body: unknown): Promise<T> {
  return apiRequest<T>(path, { method: 'POST', body });
}

export function apiPatch<T>(path: string, body: unknown): Promise<T> {
  return apiRequest<T>(path, { method: 'PATCH', body });
}

export function apiPut<T>(path: string, body: unknown): Promise<T> {
  return apiRequest<T>(path, { method: 'PUT', body });
}
