import {
  Activity,
  Bell,
  Container,
  DatabaseBackup,
  FileClock,
  FolderKanban,
  GitBranch,
  Hammer,
  LayoutDashboard,
  Package,
  Rocket,
  RotateCcw,
  ScrollText,
  Server,
  Settings,
  ShieldCheck,
  Tag,
  User,
  Users,
  Workflow,
  type LucideIcon,
} from 'lucide-react';

export interface NavItem {
  path: string;
  label: string;
  icon: LucideIcon;
  description: string;
}

export interface NavGroup {
  label: string;
  items: NavItem[];
}

export const navGroups: NavGroup[] = [
  {
    label: 'Overview',
    items: [
      {
        path: '/dashboard',
        label: 'Dashboard',
        icon: LayoutDashboard,
        description: 'Platform summary, system health and recent activity.',
      },
      {
        path: '/self-service',
        label: 'Self-Service Portal',
        icon: User,
        description: 'Your projects, pipeline status, release history and deployment requests.',
      },
    ],
  },
  {
    label: 'Delivery',
    items: [
      { path: '/projects', label: 'Projects', icon: FolderKanban, description: 'Projects, repositories, environments and health.' },
      { path: '/source-control', label: 'Source Control', icon: GitBranch, description: 'Gitea repositories, branches, commits, pull requests and webhooks.' },
      { path: '/pipelines', label: 'CI/CD Pipelines', icon: Workflow, description: 'Pipeline runs, stages, durations and console output.' },
      { path: '/builds', label: 'Build Management', icon: Hammer, description: 'Build history, results, logs and artifacts.' },
    ],
  },
  {
    label: 'Runtime',
    items: [
      { path: '/containers', label: 'Container Management', icon: Container, description: 'Containers, images, volumes, usage and health.' },
      { path: '/registry', label: 'Registry', icon: Package, description: 'Image repositories, tags and vulnerability information.' },
      { path: '/deployments', label: 'Deployment', icon: Rocket, description: 'Environment deployments, approvals and health checks.' },
      { path: '/releases', label: 'Release Management', icon: Tag, description: 'Versions, release notes, promotion and history.' },
      { path: '/rollback', label: 'Rollback', icon: RotateCcw, description: 'Rollback targets, approval, execution and history.' },
    ],
  },
  {
    label: 'Operate',
    items: [
      { path: '/security', label: 'Security Center', icon: ShieldCheck, description: 'Gitleaks, Trivy, SonarQube, SBOM and signing status.' },
      { path: '/infrastructure', label: 'Infrastructure', icon: Server, description: 'Host, CPU, memory, disk, network and services.' },
      { path: '/monitoring', label: 'Monitoring', icon: Activity, description: 'Prometheus metrics, availability, latency and error rates.' },
      { path: '/logs', label: 'Logs', icon: ScrollText, description: 'Centralized logs from Loki with search and filtering.' },
      { path: '/alerts', label: 'Alerts', icon: Bell, description: 'Active and resolved alerts from Alertmanager.' },
      { path: '/backup', label: 'Backup & Recovery', icon: DatabaseBackup, description: 'Backup schedules, history, verification and restore.' },
    ],
  },
  {
    label: 'Governance',
    items: [
      { path: '/users', label: 'User Management', icon: Users, description: 'Users, roles, permissions and account status.' },
      { path: '/audit', label: 'Audit Logs', icon: FileClock, description: 'User activity, changes and security-relevant actions.' },
      { path: '/settings', label: 'Settings', icon: Settings, description: 'General, theme, integrations, authentication and backup.' },
    ],
  },
];

export const allNavItems: NavItem[] = navGroups.flatMap((group) => group.items);
