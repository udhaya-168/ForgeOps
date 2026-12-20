import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { App } from '../App';
import { ThemeProvider } from '../theme/ThemeProvider';
import { vi } from 'vitest';

function renderMonitoring() {
  localStorage.setItem('forgeops.token', 'test-token');
  return render(
    <ThemeProvider>
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={['/monitoring']}>
        <App />
      </MemoryRouter>
    </ThemeProvider>,
  );
}

beforeEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

test('renders Prometheus targets', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => [
      { job: 'prometheus', instance: 'localhost:9090', health: 'up', lastError: '', lastScrape: '2026-12-19T17:00:00Z' },
      { job: 'node', instance: 'localhost:9100', health: 'up', lastError: '', lastScrape: '2026-12-19T17:00:00Z' },
    ],
  } as Response);

  renderMonitoring();

  expect(await screen.findByText('prometheus')).toBeInTheDocument();
  expect(screen.getByText('localhost:9090')).toBeInTheDocument();
  expect(screen.getByText('2/2')).toBeInTheDocument();
});
