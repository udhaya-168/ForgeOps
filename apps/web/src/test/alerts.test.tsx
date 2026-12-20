import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { App } from '../App';
import { ThemeProvider } from '../theme/ThemeProvider';
import { vi } from 'vitest';

function renderAlerts() {
  localStorage.setItem('forgeops.token', 'test-token');
  return render(
    <ThemeProvider>
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={['/alerts']}>
        <App />
      </MemoryRouter>
    </ThemeProvider>,
  );
}

beforeEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

test('renders active alerts from the API', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => [
      {
        labels: { alertname: 'ServiceDown', severity: 'critical' },
        annotations: { summary: 'Gitea is down' },
        status: { state: 'active' },
        startsAt: '2026-12-19T17:00:00Z',
      },
    ],
  } as Response);

  renderAlerts();

  expect(await screen.findByText('ServiceDown')).toBeInTheDocument();
  expect(screen.getByText('Gitea is down')).toBeInTheDocument();
  expect(screen.getByText('critical')).toBeInTheDocument();
});

test('renders empty state when there are no alerts', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => [],
  } as Response);

  renderAlerts();

  expect(await screen.findByText('No active alerts')).toBeInTheDocument();
});
