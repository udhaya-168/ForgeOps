import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';
import { App } from '../App';
import { setToken } from '../lib/api';
import { ThemeProvider } from '../theme/ThemeProvider';

const CLEAN_STATUS = {
  gitleaks: {
    config_present: true,
    extends_default_rules: true,
    custom_rules: 1,
    allowlists: 1,
    canary_rule: true,
  },
  reports: {
    gitleaks: {
      present: true,
      status: 'clean',
      updated_at: '2026-12-19T21:00:00Z',
      size_bytes: 3,
      findings: 0,
    },
    trivy: {
      present: true,
      status: 'clean',
      updated_at: '2026-12-19T21:00:00Z',
      size_bytes: 167181,
      vulnerabilities: 0,
      artifact: 'api-image.tar',
    },
  },
  gate_status: 'clean',
};

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

function renderSecurity() {
  setToken('test-token');
  return render(
    <ThemeProvider>
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={['/security']}>
        <App />
      </MemoryRouter>
    </ThemeProvider>,
  );
}

beforeEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

test('renders security gate and sanitized scan metadata', async () => {
  const fetchMock = vi
    .spyOn(globalThis, 'fetch')
    .mockResolvedValue(jsonResponse(CLEAN_STATUS));

  renderSecurity();

  expect(
    screen.getByRole('heading', { name: 'Security Center' }),
  ).toBeInTheDocument();
  expect(await screen.findByText('all reports clean')).toBeInTheDocument();
  expect(screen.getByText('canary rule configured')).toBeInTheDocument();
  expect(screen.getByText('0 findings')).toBeInTheDocument();
  expect(screen.getByText('0 vulnerabilities')).toBeInTheDocument();
  expect(screen.getByText('api-image.tar')).toBeInTheDocument();
  expect(screen.getByText('163.3 KiB')).toBeInTheDocument();
  expect(screen.getByText('Loaded')).toBeInTheDocument();
  expect(screen.getByText('Enabled')).toBeInTheDocument();
  expect(screen.getByText('Configured')).toBeInTheDocument();
  expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/security/status');
});

test('renders incomplete state when config and reports are missing', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(
    jsonResponse({
      gitleaks: {
        config_present: false,
        extends_default_rules: false,
        custom_rules: 0,
        allowlists: 0,
        canary_rule: false,
      },
      reports: {
        gitleaks: {
          present: false,
          status: 'missing',
          updated_at: null,
          size_bytes: 0,
          findings: null,
        },
        trivy: {
          present: false,
          status: 'missing',
          updated_at: null,
          size_bytes: 0,
          vulnerabilities: null,
          artifact: null,
        },
      },
      gate_status: 'incomplete',
    }),
  );

  renderSecurity();

  expect(await screen.findByText('reports incomplete')).toBeInTheDocument();
  expect(screen.getByText('0/2')).toBeInTheDocument();
  expect(screen.getByText('Not found')).toBeInTheDocument();
  expect(screen.getByText('Not configured')).toBeInTheDocument();
  expect(screen.getAllByText('count unavailable')).toHaveLength(2);
});

test('shows the API error when security status fails', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(
    jsonResponse({ detail: 'Security data unavailable: OSError' }, 503),
  );

  renderSecurity();

  expect(
    await screen.findByText('Security data unavailable: OSError'),
  ).toBeInTheDocument();
});
