import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { App } from '../App';
import { ThemeProvider } from '../theme/ThemeProvider';
import { vi } from 'vitest';

beforeEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

test('renders repositories from the API', async () => {
  localStorage.setItem('forgeops.token', 'test-token');
  vi.spyOn(globalThis, 'fetch').mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => [
      {
        id: 1,
        name: 'ForgeOps',
        full_name: 'forgeopsadmin/ForgeOps',
        owner: 'forgeopsadmin',
        description: 'Self-Hosted Enterprise DevOps Automation Platform',
        default_branch: 'main',
        private: false,
        empty: false,
        html_url: 'http://127.0.0.1:3001/forgeopsadmin/ForgeOps',
        updated_at: '2026-12-19T18:07:11Z',
        language: '',
      },
    ],
  } as Response);

  render(
    <ThemeProvider>
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={['/source-control']}>
        <App />
      </MemoryRouter>
    </ThemeProvider>,
  );

  expect(await screen.findByText('forgeopsadmin/ForgeOps')).toBeInTheDocument();
  expect(screen.getByText('main')).toBeInTheDocument();
});
