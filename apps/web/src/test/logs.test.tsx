import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { App } from '../App';
import { ThemeProvider } from '../theme/ThemeProvider';
import { vi } from 'vitest';

beforeEach(() => { localStorage.clear(); vi.restoreAllMocks(); });

test('renders log entries from the API', async () => {
  localStorage.setItem('forgeops.token', 'test-token');
  vi.spyOn(globalThis, 'fetch').mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => [{ ts: '1797704223634913000', line: 'hello from loki', job: 'forgeops-journal', container: 'forgeops-api', level: 'info' }],
  } as Response);

  render(<ThemeProvider><MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={['/logs']}><App /></MemoryRouter></ThemeProvider>);
  expect(await screen.findByText('hello from loki')).toBeInTheDocument();
  expect(screen.getByText('forgeops-api')).toBeInTheDocument();
});


test('queries the selected time range', async () => {
  localStorage.setItem('forgeops.token', 'test-token');
  const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => [],
  } as Response);

  render(<ThemeProvider><MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={['/logs']}><App /></MemoryRouter></ThemeProvider>);
  await screen.findByText('No logs found');

  fireEvent.change(screen.getByLabelText('Time range'), {
    target: { value: '1440' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Run' }));

  await waitFor(() => {
    expect(
      fetchMock.mock.calls.some(([url]) => String(url).includes('since_minutes=1440')),
    ).toBe(true);
  });
});
