import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import { App } from '../App';
import { setToken } from '../lib/api';
import { ThemeProvider } from '../theme/ThemeProvider';

const DEPLOY_EVENT = {
  timestamp: '2026-12-19T21:49:18+05:30',
  kind: 'deploy',
  outcome: 'success',
  image: 'forgeops-task-api:ci-smoke',
  serving_port: 3010,
  previous_port: 3000,
  candidate_port: null,
  retired_port: null,
  verify_port: null,
  detail: 'initial rollout',
};

const ROLLBACK_EVENT = {
  timestamp: '2026-12-19T21:49:20+05:30',
  kind: 'rollback',
  outcome: 'success',
  image: null,
  serving_port: 3000,
  previous_port: null,
  candidate_port: null,
  retired_port: 3010,
  verify_port: null,
  detail: 'restored previous backend',
};

const RESPONSES: Record<string, unknown> = {
  '/api/v1/summary': {
    status: 'up',
    services: [{ name: 'Task API', status: 'up', version: '0.1.0' }],
    sections: [{ name: 'Delivery', metrics: { pipelines: 1 } }],
  },
  '/api/v1/alerts': [
    {
      labels: { alertname: 'HighErrorRate', severity: 'warning' },
      annotations: { summary: 'Errors elevated' },
      status: { state: 'active' },
      startsAt: '2026-12-20T00:00:00Z',
    },
  ],
  '/api/v1/monitoring/targets': [
    {
      job: 'task-api',
      instance: '127.0.0.1:3000',
      health: 'up',
      lastScrape: '2026-12-20T00:00:00Z',
      lastError: '',
    },
  ],
  '/api/v1/source-control/repos': [
    {
      id: 1,
      name: 'ForgeOps',
      full_name: 'local/ForgeOps',
      owner: 'local',
      description: 'Platform repository',
      default_branch: 'main',
      private: true,
      empty: false,
      html_url: 'http://127.0.0.1:3001/local/ForgeOps',
      updated_at: '2026-12-20T00:00:00Z',
      language: 'TypeScript',
    },
  ],
  '/api/v1/pipelines/jobs': [
    {
      name: 'forgeops-pipeline',
      color: 'blue',
      last_build: {
        number: 7,
        result: 'SUCCESS',
        timestamp: 1766180000000,
        duration_ms: 123000,
        building: false,
      },
    },
  ],
  '/api/v1/logs/query': [
    {
      ts: '1797704223634913000',
      line: 'request completed',
      job: 'forgeops-journal',
      container: 'forgeops-api',
      level: 'info',
    },
  ],
  '/api/v1/containers': [
    {
      id: 'abc123',
      name: 'forgeops-api',
      image: 'localhost/forgeops-platform-api:0.1.0',
      state: 'running',
      status: 'Up 1 minute',
      ports: ['127.0.0.1:8090->8090'],
    },
  ],
  '/api/v1/registry/images': [
    {
      id: 'abc123def456',
      tags: ['localhost/forgeops-task-api:0.1.0'],
      created: 1766140000,
      size_bytes: 157286400,
      containers: 1,
      in_use: true,
    },
  ],
  '/api/v1/registry/repositories': [],
  '/api/v1/registry/cleanup-proposals': {
    proposed: [],
    scanned_repositories: 0,
    images_available: false,
    note: 'Proposals only. Nothing is deleted automatically.',
  },
  '/api/v1/releases/passports': [],
  '/api/v1/releases': {
    current: {
      available: true,
      serving_upstream: 'api_green',
      serving_port: 3000,
      standby_upstream: 'api_blue',
      standby_port: 3010,
    },
    log_available: true,
    total: 2,
    events: [ROLLBACK_EVENT, DEPLOY_EVENT],
  },
  '/api/v1/releases/actions': {
    enabled: true,
    busy: false,
    role: 'developer',
    deploy_script_available: true,
    rollback_script_available: true,
    can_deploy: true,
    can_rollback: true,
  },
  '/api/v1/backup/restic/status': {
    available: false,
    repository_configured: false,
    password_file_configured: false,
    snapshots: [],
    error: 'restic is not installed',
  },
  '/api/v1/backup/restic/runs': [],
  '/api/v1/security/findings': [],
  '/api/v1/security/tools': [],
  '/api/v1/security/status': {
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
        updated_at: '2026-12-20T00:00:00Z',
        size_bytes: 3,
        findings: 0,
      },
      trivy: {
        present: true,
        status: 'clean',
        updated_at: '2026-12-20T00:00:00Z',
        size_bytes: 167181,
        vulnerabilities: 0,
        artifact: 'api-image.tar',
      },
    },
    gate_status: 'clean',
  },
  '/api/v1/infrastructure/metrics': {
    hostname: 'test-host',
    os: 'Ubuntu 22.04',
    machine: 'x86_64',
    cpu_cores: 2,
    load_1: 0.1,
    load_5: 0.1,
    load_15: 0.1,
    memory_total_bytes: 17179869184,
    memory_used_bytes: 4294967296,
    memory_used_percent: 25,
    disk_total_bytes: 107374182400,
    disk_used_bytes: 53687091200,
    disk_used_percent: 50,
    uptime_seconds: 90061,
  },
  '/api/v1/backup/runs': {
    available: true,
    total: 1,
    runs: [
      {
        id: '20261219T215424',
        created_at: '2026-12-19T21:54:24',
        status: 'complete',
        manifest_present: true,
        checksums_present: true,
        quiesce: true,
        git_branch: 'main',
        git_commit: 'd4a3a22',
        file_count: 3,
        size_bytes: 157286400,
        files: ['SHA256SUMS', 'manifest.txt', 'postgres-forgeops.sql.gz'],
      },
    ],
  },
  '/api/v1/users': [
    {
      id: 1,
      username: 'alice',
      role: 'admin',
      is_active: true,
      created_at: '2026-12-20T00:00:00Z',
      last_login_at: null,
    },
  ],
  '/api/v1/audit': [
    {
      id: 1,
      created_at: '2026-12-20T00:00:00Z',
      actor: 'alice',
      action: 'auth.login',
      target: null,
      outcome: 'success',
      detail: 'login',
      client_ip: '127.0.0.1',
    },
  ],
  '/api/v1/intelligence/resources': {
    level: 'ok',
    reasons: [],
    metrics: { cpu_count: 4, load_1: 0.4, memory_percent: 40, disk_percent: 50 },
    can_schedule: true,
  },
  '/api/v1/self-service': {
    user: { username: 'admin', role: 'admin' },
    capabilities: { can_request_deployment: true, can_decide_deployment: true },
    projects: [
      {
        id: 1,
        name: 'ForgeOps Platform',
        slug: 'forgeops-platform',
        environment: 'local',
        owner: 'platform-team',
        health: 'configured',
      },
    ],
    environments: ['local'],
    release: {
      current: {
        available: true,
        serving_upstream: 'api_green',
        serving_port: 3000,
        standby_upstream: 'api_blue',
        standby_port: 3010,
      },
      recent: [],
    },
    pipelines: { available: true, jobs: [] },
    deployment_requests: [],
    documentation: [{ title: 'Platform overview', path: 'README.md' }],
  },
  '/api/v1/projects': [
    {
      id: 1,
      name: 'ForgeOps Platform',
      slug: 'forgeops-platform',
      description: 'Self-hosted engineering platform',
      repository_url: 'http://127.0.0.1:3001/forgeopsadmin/ForgeOps.git',
      default_branch: 'main',
      environment: 'local',
      owner: 'platform-team',
      build_config: '',
      deploy_config: '',
      is_archived: false,
      health: 'configured',
      created_at: '2026-12-20T00:00:00+00:00',
      updated_at: '2026-12-20T00:00:00+00:00',
    },
  ],
  '/api/v1/settings': {
    app_name: 'ForgeOps Test',
    version: '0.2.0',
    environment: 'test',
    database_dialect: 'sqlite',
    token_ttl_minutes: 480,
    request_timeout_seconds: 3,
    integrations: [{ name: 'Gitea', endpoint: 'http://127.0.0.1:3001' }],
  },
  '/api/v1/settings/ai': {
    provider: 'openai-compatible',
    endpoint: 'http://127.0.0.1:9999/v1',
    model: 'test-model',
    enabled: false,
    timeout_seconds: 30,
    api_key_set: false,
    api_key_masked: null,
    updated_at: null,
    updated_by: null,
  },
  '/api/v1/settings/ai/history': [],
};

const ROUTES = [
  { path: '/dashboard', heading: 'Dashboard', marker: 'Task API' },
  { path: '/projects', heading: 'Projects', marker: 'ForgeOps Platform' },
  { path: '/self-service', heading: 'Self-Service Portal', marker: 'ForgeOps Platform' },
  { path: '/source-control', heading: 'Source Control', marker: 'local/ForgeOps' },
  { path: '/pipelines', heading: 'CI/CD Pipelines', marker: 'forgeops-pipeline' },
  { path: '/builds', heading: 'Build Management', marker: 'forgeops-pipeline' },
  { path: '/logs', heading: 'Logs', marker: 'request completed' },
  { path: '/containers', heading: 'Container Management', marker: 'forgeops-api' },
  { path: '/registry', heading: 'Registry', marker: 'localhost/forgeops-task-api:0.1.0' },
  { path: '/deployments', heading: 'Deployment', marker: 'initial rollout' },
  { path: '/releases', heading: 'Release Management', marker: 'initial rollout' },
  { path: '/rollback', heading: 'Rollback', marker: 'restored previous backend' },
  { path: '/security', heading: 'Security Center', marker: 'all reports clean' },
  { path: '/infrastructure', heading: 'Infrastructure', marker: 'test-host' },
  { path: '/monitoring', heading: 'Monitoring', marker: 'task-api' },
  { path: '/alerts', heading: 'Alerts', marker: 'HighErrorRate' },
  { path: '/backup', heading: 'Backup & Recovery', marker: 'backup root available' },
  { path: '/users', heading: 'User Management', marker: 'alice' },
  { path: '/audit', heading: 'Audit Logs', marker: 'auth.login' },
  { path: '/settings', heading: 'Settings', marker: 'ForgeOps Test' },
  { path: '/does-not-exist', heading: 'Page not found', marker: 'Page not found' },
] as const;

const THEMES = ['dark', 'light'] as const;

function renderRoute(path: string, theme: (typeof THEMES)[number]) {
  localStorage.setItem('forgeops.theme', theme);
  setToken('test-token');
  return render(
    <ThemeProvider>
      <MemoryRouter
        initialEntries={[path]}
        future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
      >
        <App />
      </MemoryRouter>
    </ThemeProvider>,
  );
}

let consoleError: ReturnType<typeof vi.spyOn>;

beforeEach(() => {
  localStorage.clear();
  document.documentElement.removeAttribute('data-theme');
  vi.restoreAllMocks();
  consoleError = vi.spyOn(console, 'error').mockImplementation(() => undefined);
});

afterEach(() => {
  expect(consoleError).not.toHaveBeenCalled();
});

describe.each(THEMES)('%s theme route smoke', (theme) => {
  test.each(ROUTES)(
    '$path renders without console errors',
    async ({ path, heading, marker }) => {
      const fetchMock = vi
        .spyOn(globalThis, 'fetch')
        .mockImplementation(async (input) => {
          const url = new URL(String(input), 'http://localhost');
          const body = RESPONSES[url.pathname];
          if (body === undefined) {
            throw new Error(`Unexpected request: ${url.pathname}`);
          }
          return {
            ok: true,
            status: 200,
            json: async () => body,
          } as Response;
        });

      renderRoute(path, theme);

      expect(
        await screen.findByRole('heading', { level: 1, name: heading }),
      ).toBeInTheDocument();
      expect(document.documentElement).toHaveAttribute('data-theme', theme);
      expect((await screen.findAllByText(marker)).length).toBeGreaterThan(0);
      if (path === '/does-not-exist') {
        expect(fetchMock).not.toHaveBeenCalled();
      }
    },
  );

  test('login page renders without console errors', async () => {
    localStorage.setItem('forgeops.theme', theme);
    render(
      <ThemeProvider>
        <MemoryRouter
          initialEntries={['/login']}
          future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
        >
          <App />
        </MemoryRouter>
      </ThemeProvider>,
    );

    expect(
      screen.getByRole('heading', { level: 1, name: 'Sign in' }),
    ).toBeInTheDocument();
    expect(document.documentElement).toHaveAttribute('data-theme', theme);
  });
});
