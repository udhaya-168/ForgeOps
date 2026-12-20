export type ReleaseEvent = {
  timestamp: string;
  kind: 'deploy' | 'rollback';
  outcome: 'success' | 'failed';
  image: string | null;
  serving_port: number | null;
  previous_port: number | null;
  candidate_port: number | null;
  retired_port: number | null;
  verify_port: number | null;
  detail: string | null;
};

export type ReleaseCurrent = {
  available: boolean;
  serving_upstream: string | null;
  serving_port: number | null;
  standby_upstream: string | null;
  standby_port: number | null;
};

export type ReleaseHistory = {
  current: ReleaseCurrent;
  log_available: boolean;
  total: number;
  events: ReleaseEvent[];
};

export type ReleaseActionStatus = {
  enabled: boolean;
  busy: boolean;
  role: 'admin' | 'developer' | 'viewer';
  deploy_script_available: boolean;
  rollback_script_available: boolean;
  can_deploy: boolean;
  can_rollback: boolean;
};

export type ReleaseActionResponse = {
  action: 'deploy' | 'rollback';
  outcome: 'success' | 'failure';
  exit_code: number | null;
  duration_ms: number;
  target: string | null;
  detail: string;
};

export function actionUnavailableReason(
  status: ReleaseActionStatus,
  action: 'deploy' | 'rollback',
): string | null {
  if (!status.enabled) {
    return 'Guarded release actions are disabled in this runtime. Enable FORGEOPS_ACTIONS_ENABLED on a host-run Platform API to allow them.';
  }
  if (status.role === 'viewer') {
    return 'Developer or admin role is required to run release actions.';
  }
  const scriptAvailable =
    action === 'deploy'
      ? status.deploy_script_available
      : status.rollback_script_available;
  if (!scriptAvailable) {
    return action === 'deploy'
      ? 'Deploy script is not available or not executable.'
      : 'Rollback script is not available or not executable.';
  }
  if (status.busy) {
    return 'A release action is already in progress.';
  }
  return null;
}

export function formatReleaseTime(value: string): string {
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString();
}

export function formatTransfer(event: ReleaseEvent): string {
  if (event.kind === 'rollback') {
    if (event.serving_port !== null && event.retired_port !== null) {
      return `${event.retired_port} → ${event.serving_port}`;
    }
    if (event.serving_port !== null) return `to ${event.serving_port}`;
    if (event.verify_port !== null) return `verify ${event.verify_port}`;
    return '—';
  }
  if (event.serving_port !== null && event.previous_port !== null) {
    return `${event.previous_port} → ${event.serving_port}`;
  }
  if (event.candidate_port !== null) return `candidate ${event.candidate_port}`;
  if (event.serving_port !== null) return `to ${event.serving_port}`;
  return '—';
}

export function currentBackendLabel(
  current: ReleaseCurrent | undefined,
  which: 'serving' | 'standby',
): string {
  if (!current?.available) return 'unavailable';
  const upstream =
    which === 'serving' ? current.serving_upstream : current.standby_upstream;
  const port = which === 'serving' ? current.serving_port : current.standby_port;
  return upstream && port !== null ? `${upstream} :${port}` : 'unavailable';
}
