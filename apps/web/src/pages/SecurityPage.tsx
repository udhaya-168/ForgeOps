import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { DataTable, type Column } from '../components/ui/DataTable';
import { PageHeader } from '../components/ui/PageHeader';
import {
  Button,
  Card,
  ErrorState,
  Spinner,
  StatusBadge,
  type StatusTone,
} from '../components/ui/primitives';
import { apiGet, type ApiError } from '../lib/api';
import { formatBytes, formatDateTime } from '../lib/format';

type GitleaksConfig = {
  config_present: boolean;
  extends_default_rules: boolean;
  custom_rules: number;
  allowlists: number;
  canary_rule: boolean;
};

type GitleaksReport = {
  present: boolean;
  status: string;
  updated_at: string | null;
  size_bytes: number;
  findings: number | null;
};

type TrivyReport = {
  present: boolean;
  status: string;
  updated_at: string | null;
  size_bytes: number;
  vulnerabilities: number | null;
  artifact: string | null;
};

type SecurityStatus = {
  gitleaks: GitleaksConfig;
  reports: {
    gitleaks: GitleaksReport;
    trivy: TrivyReport;
  };
  gate_status: string;
};

type ReportRow = {
  tool: string;
  status: string;
  summary: string;
  artifact: string;
  updated_at: string | null;
  size_bytes: number;
};

function toneForGate(status: string): StatusTone {
  if (status === 'clean') return 'success';
  if (status === 'findings') return 'error';
  return 'warning';
}

function toneForReport(status: string): StatusTone {
  if (status === 'clean') return 'success';
  if (status === 'findings' || status === 'invalid') return 'error';
  return 'warning';
}

const reportColumns: Column<ReportRow>[] = [
  {
    key: 'tool',
    header: 'Tool',
    render: (row) => row.tool,
  },
  {
    key: 'status',
    header: 'Status',
    render: (row) => (
      <StatusBadge tone={toneForReport(row.status)}>{row.status}</StatusBadge>
    ),
  },
  {
    key: 'summary',
    header: 'Summary',
    render: (row) => row.summary,
  },
  {
    key: 'artifact',
    header: 'Artifact',
    render: (row) =>
      row.artifact !== '—' ? (
        <code>{row.artifact}</code>
      ) : (
        <span className="muted">—</span>
      ),
  },
  {
    key: 'updated',
    header: 'Updated',
    render: (row) => formatDateTime(row.updated_at),
  },
  {
    key: 'size',
    header: 'Size',
    render: (row) => formatBytes(row.size_bytes),
  },
];

function reportRows(status: SecurityStatus): ReportRow[] {
  const gitleaks = status.reports.gitleaks;
  const trivy = status.reports.trivy;
  return [
    {
      tool: 'Gitleaks',
      status: gitleaks.status,
      summary:
        gitleaks.findings !== null
          ? `${gitleaks.findings} findings`
          : 'count unavailable',
      artifact: '—',
      updated_at: gitleaks.updated_at,
      size_bytes: gitleaks.size_bytes,
    },
    {
      tool: 'Trivy',
      status: trivy.status,
      summary:
        trivy.vulnerabilities !== null
          ? `${trivy.vulnerabilities} vulnerabilities`
          : 'count unavailable',
      artifact: trivy.artifact ?? '—',
      updated_at: trivy.updated_at,
      size_bytes: trivy.size_bytes,
    },
  ];
}

export function SecurityPage() {
  const navigate = useNavigate();
  const [status, setStatus] = useState<SecurityStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiGet<SecurityStatus>('/api/v1/security/status');
      setStatus(data);
    } catch (e) {
      const err = e as ApiError;
      if (err.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setError(err.message || 'Failed to load security status');
    } finally {
      setLoading(false);
    }
  }, [navigate]);

  useEffect(() => {
    void load();
  }, [load]);

  const config = status?.gitleaks;
  const reports = status?.reports;
  const presentCount = reports
    ? Number(reports.gitleaks.present) + Number(reports.trivy.present)
    : 0;
  const gateBadge =
    status?.gate_status === 'clean'
      ? 'all reports clean'
      : status?.gate_status === 'findings'
        ? 'findings detected'
        : 'reports incomplete';

  return (
    <div className="page">
      <PageHeader
        title="Security Center"
        description="Read-only security gate metadata from Gitleaks and Trivy reports. Scans are not executed from the portal."
        actions={
          <Button variant="secondary" onClick={() => void load()}>
            Refresh
          </Button>
        }
      />

      {loading && !status && <Spinner label="Loading security status…" />}
      {!loading && error && (
        <ErrorState description={error} onRetry={() => void load()} />
      )}

      {status && !error && config && reports && (
        <>
          <div className="summary-grid">
            <div className="summary-card">
              <span className="summary-label">Scan gate</span>
              <span className="summary-value">{status.gate_status}</span>
              <StatusBadge tone={toneForGate(status.gate_status)}>
                {gateBadge}
              </StatusBadge>
            </div>
            <div className="summary-card">
              <span className="summary-label">Gitleaks custom rules</span>
              <span className="summary-value">{config.custom_rules}</span>
              <StatusBadge tone={config.canary_rule ? 'success' : 'warning'}>
                {config.canary_rule ? 'canary rule configured' : 'canary rule missing'}
              </StatusBadge>
            </div>
            <div className="summary-card">
              <span className="summary-label">Trivy vulnerabilities</span>
              <span className="summary-value">
                {reports.trivy.vulnerabilities ?? '—'}
              </span>
              <StatusBadge tone={toneForReport(reports.trivy.status)}>
                {reports.trivy.status}
              </StatusBadge>
            </div>
            <div className="summary-card">
              <span className="summary-label">Reports present</span>
              <span className="summary-value">{presentCount}/2</span>
              <StatusBadge tone="neutral">read-only metadata</StatusBadge>
            </div>
          </div>

          <div className="dashboard-grid">
            <Card
              title="Gitleaks configuration"
              subtitle="Source: security/gitleaks.toml (parsed for counts only; rule expressions are not returned)."
            >
              <div className="table-wrap">
                <table className="data-table">
                  <tbody>
                    <tr>
                      <th>Config file</th>
                      <td>{config.config_present ? 'Loaded' : 'Not found'}</td>
                    </tr>
                    <tr>
                      <th>Default rules</th>
                      <td>
                        {config.extends_default_rules ? 'Enabled' : 'Not enabled'}
                      </td>
                    </tr>
                    <tr>
                      <th>Custom rules</th>
                      <td>{config.custom_rules}</td>
                    </tr>
                    <tr>
                      <th>Allowlists</th>
                      <td>{config.allowlists}</td>
                    </tr>
                    <tr>
                      <th>Canary rule</th>
                      <td>{config.canary_rule ? 'Configured' : 'Not configured'}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </Card>

            <Card
              title="Report inventory"
              subtitle="Source: security/reports — counts and file metadata only, never report contents."
            >
              <p className="muted small">
                Gate status is derived from the latest local Gitleaks and Trivy
                report files. Run <code>./scripts/security-scan.sh</code> to refresh
                them.
              </p>
            </Card>
          </div>

          <Card
            title="Scan reports"
            subtitle="Read-only metadata; report entries and secrets are never exposed."
          >
            <DataTable
              columns={reportColumns}
              rows={reportRows(status)}
              rowKey={(row) => row.tool}
              loading={loading}
              error={error ?? undefined}
              onRetry={() => void load()}
              emptyTitle="No scan reports"
              emptyDescription="No security scan reports have been written yet."
            />
          </Card>
        </>
      )}
    </div>
  );
}
