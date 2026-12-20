import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { App } from '../App';
import { ThemeProvider } from '../theme/ThemeProvider';
import { vi } from 'vitest';

beforeEach(() => { localStorage.clear(); vi.restoreAllMocks(); });

test('renders Jenkins jobs', async () => {
  localStorage.setItem('forgeops.token', 'test-token');
  vi.spyOn(globalThis, 'fetch').mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => [{
      name: 'forgeops-pipeline', color: 'red', url: 'http://127.0.0.1:8082/job/forgeops-pipeline/',
      last_build: { number: 25, result: 'FAILURE', timestamp: 1797703863643, duration_ms: 10661, building: false, url: 'http://127.0.0.1:8082/job/forgeops-pipeline/25/' }
    }],
  } as Response);

  render(<ThemeProvider><MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={['/pipelines']}><App /></MemoryRouter></ThemeProvider>);
  expect(await screen.findByText('forgeops-pipeline')).toBeInTheDocument();
  expect(screen.getByText('#25')).toBeInTheDocument();
});
