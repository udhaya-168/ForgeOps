import { fireEvent, render, screen, waitFor } from '@testing-library/react';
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

const TOOLS = [
  { name: 'Syft', available: false, detail: 'syft' },
  { name: 'Cosign', available: false, detail: 'cosign' },
  { name: 'Cosign public key', available: false, detail: 'not configured' },
];

const FINDING = {
  id: 7,
  passport_id: 1,
  fingerprint: 'passport:1:security_scan',
  source: 'passport_policy',
  kind: 'security_scan',
  severity: 'critical',
  title: 'Security scan evidence missing',
  detail: 'Release passport 1 has no present security_scan evidence',
  status: 'open',
  resolution_note: null,
  resolved_by: null,
  created_at: '2026-12-20T00:00:00+00:00',
  updated_at: '2026-12-20T00:00:00+00:00',
};

function mockSecurity(
  statusBody: unknown,
  statusCode = 200,
  findings: unknown = [],
  tools: unknown = TOOLS,
) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const url = new URL(String(input), 'http://localhost');
    const method = init?.method ?? 'GET';
    if (url.pathname === '/api/v1/security/status') {
      return jsonResponse(statusBody, statusCode);
    }
    if (url.pathname === '/api/v1/security/findings' && method === 'GET') {
      return jsonResponse(findings);
    }
    if (url.pathname === '/api/v1/security/findings/7' && method === 'PATCH') {
      return jsonResponse({ ...FINDING, status: 'remediated', resolved_by: 'admin' });
    }
    if (url.pathname === '/api/v1/security/tools') return jsonResponse(tools);
    throw new Error(`Unexpected request: ${method} ${url.pathname}`);
  });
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
  const fetchMock = mockSecurity(CLEAN_STATUS);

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
  mockSecurity({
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
  });

  renderSecurity();

  expect(await screen.findByText('reports incomplete')).toBeInTheDocument();
  expect(screen.getByText('0/2')).toBeInTheDocument();
  expect(screen.getByText('Not found')).toBeInTheDocument();
  expect(screen.getByText('Not configured')).toBeInTheDocument();
  expect(screen.getAllByText('count unavailable')).toHaveLength(2);
});

test('shows the API error when security status fails', async () => {
  mockSecurity({ detail: 'Security data unavailable: OSError' }, 503);

  renderSecurity();

  expect(
    await screen.findByText('Security data unavailable: OSError'),
  ).toBeInTheDocument();
});


test('lists findings and records remediation with a note', async () => {
  const fetchMock = mockSecurity(CLEAN_STATUS, 200, [FINDING]);

  renderSecurity();

  expect(
    await screen.findByText('Security scan evidence missing'),
  ).toBeInTheDocument();
  expect(screen.getByText('critical')).toBeInTheDocument();

  fireEvent.click(screen.getByRole('button', { name: 'Remediate' }));
  fireEvent.change(screen.getByLabelText('Resolution note'), {
    target: { value: 'scan re-run' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Mark remediated' }));

  await waitFor(() => {
    const patchCall = fetchMock.mock.calls.find(([, init]) => init?.method === 'PATCH');
    expect(patchCall).toBeDefined();
    expect(JSON.parse(String(patchCall![1]!.body))).toEqual({
      status: 'remediated',
      note: 'scan re-run',
    });
  });
});
