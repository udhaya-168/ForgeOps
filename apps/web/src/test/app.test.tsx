import { act, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';
import { App } from '../App';
import { ThemeProvider } from '../theme/ThemeProvider';
import { notifyUnauthorized, setToken } from '../lib/api';

function renderApp(initial: string) {
  return render(
    <ThemeProvider>
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={[initial]}>
        <App />
      </MemoryRouter>
    </ThemeProvider>,
  );
}

beforeEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
  vi.spyOn(globalThis, 'fetch').mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => [],
  } as Response);
});

test('renders login page at root without exposing default credentials', () => {
  renderApp('/login');

  expect(screen.getByRole('heading', { name: 'Sign in' })).toBeInTheDocument();
  expect(screen.getByText('Enter your ForgeOps credentials')).toBeInTheDocument();
  expect(screen.queryByText(/change-me-locally/i)).not.toBeInTheDocument();
  expect(screen.queryByText(/Forgot password/i)).not.toBeInTheDocument();
});

test('redirects unauthenticated users from protected routes to login', () => {
  renderApp('/projects');

  expect(screen.getByRole('heading', { name: 'Sign in' })).toBeInTheDocument();
  expect(screen.queryByRole('heading', { name: 'Projects' })).not.toBeInTheDocument();
});

test('renders the projects page with a real empty state', async () => {
  setToken('test-token');
  renderApp('/projects');

  expect(screen.getByRole('heading', { name: 'Projects' })).toBeInTheDocument();
  expect(await screen.findByText('No projects yet')).toBeInTheDocument();
});

test('renders not-found for unknown routes', () => {
  setToken('test-token');
  renderApp('/does-not-exist');

  expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument();
});

test('sign out clears the token and returns to login', async () => {
  setToken('test-token');
  renderApp('/projects');
  await screen.findByText('No projects yet');

  fireEvent.click(screen.getByRole('button', { name: /account/i }));
  fireEvent.click(screen.getByRole('menuitem', { name: 'Sign out' }));

  expect(
    await screen.findByRole('heading', { name: 'Sign in' }),
  ).toBeInTheDocument();
  expect(localStorage.getItem('forgeops.token')).toBeNull();
});

test('session expiry event returns the user to login', async () => {
  setToken('expired-token');
  renderApp('/projects');
  expect(screen.getByRole('heading', { name: 'Projects' })).toBeInTheDocument();
  await screen.findByText('No projects yet');

  act(() => {
    notifyUnauthorized();
  });

  expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument();
  expect(localStorage.getItem('forgeops.token')).toBeNull();
});
