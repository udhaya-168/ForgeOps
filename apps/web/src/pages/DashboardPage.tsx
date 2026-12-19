import { Card, EmptyState, StatusBadge } from '../components/ui/primitives';
import { PageHeader } from '../components/ui/PageHeader';

const SUMMARY = [
  { label: 'Projects', value: 'Total projects' },
  { label: 'Builds', value: 'Successful builds' },
  { label: 'Builds', value: 'Failed builds' },
  { label: 'Deployments', value: 'Active deployments' },
  { label: 'Security', value: 'Security findings' },
  { label: 'Infrastructure', value: 'Infrastructure health' },
];

const SERVICES = ['Gitea', 'Jenkins', 'Podman', 'Registry', 'Prometheus', 'Grafana', 'Loki', 'PostgreSQL'];

export function DashboardPage() {
  return (
    <div className="page">
      <PageHeader
        title="Dashboard"
        description="Platform summary, system health and recent activity."
      />

      <div className="summary-grid">
        {SUMMARY.map((item, index) => (
          <div className="summary-card" key={`${item.value}-${index}`}>
            <span className="summary-label">{item.value}</span>
            <span className="summary-value">—</span>
            <StatusBadge tone="neutral">Awaiting API</StatusBadge>
          </div>
        ))}
      </div>

      <div className="dashboard-grid">
        <Card
          title="Platform services"
          subtitle="Real status will come from the platform API (Milestone 2)."
        >
          <ul className="service-list">
            {SERVICES.map((service) => (
              <li key={service}>
                <span>{service}</span>
                <StatusBadge tone="neutral">unknown</StatusBadge>
              </li>
            ))}
          </ul>
        </Card>

        <Card title="Recent activity" subtitle="Commits, builds, deployments, scans and backups.">
          <EmptyState
            title="No activity yet"
            description="Activity will appear here once the platform API is connected."
          />
        </Card>
      </div>
    </div>
  );
}
