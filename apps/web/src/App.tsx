import { useEffect, type ReactNode } from 'react';
import { Navigate, Route, Routes, useNavigate } from 'react-router-dom';
import { AppShell } from './components/layout/AppShell';
import { allNavItems } from './components/layout/navigation';
import { DashboardPage } from './pages/DashboardPage';
import { ModulePage } from './pages/ModulePage';
import { NotFoundPage } from './pages/NotFoundPage';
import { LoginPage } from './pages/LoginPage';
import { ProjectsPage } from './pages/ProjectsPage';
import { SelfServicePage } from './pages/SelfServicePage';
import { AlertsPage } from './pages/AlertsPage';
import { MonitoringPage } from './pages/MonitoringPage';
import { SourceControlPage } from './pages/SourceControlPage';
import { PipelinesPage } from './pages/PipelinesPage';
import { BuildsPage } from './pages/BuildsPage';
import { LogsPage } from './pages/LogsPage';
import { ContainersPage } from './pages/ContainersPage';
import { InfrastructurePage } from './pages/InfrastructurePage';
import { UsersPage } from './pages/UsersPage';
import { AuditPage } from './pages/AuditPage';
import { RegistryPage } from './pages/RegistryPage';
import { DeploymentsPage } from './pages/DeploymentsPage';
import { ReleasesPage } from './pages/ReleasesPage';
import { RollbackPage } from './pages/RollbackPage';
import { SecurityPage } from './pages/SecurityPage';
import { BackupPage } from './pages/BackupPage';
import { SettingsPage } from './pages/SettingsPage';
import { AUTH_EXPIRED_EVENT, getToken } from './lib/api';

const implementedPaths = new Set([
  '/dashboard',
  '/projects',
  '/self-service',
  '/alerts',
  '/monitoring',
  '/source-control',
  '/pipelines',
  '/builds',
  '/logs',
  '/containers',
  '/registry',
  '/deployments',
  '/releases',
  '/rollback',
  '/security',
  '/infrastructure',
  '/backup',
  '/users',
  '/audit',
  '/settings',
]);

function RequireAuth({ children }: { children: ReactNode }) {
  if (!getToken()) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

export function App() {
  const navigate = useNavigate();

  useEffect(() => {
    const onExpired = () => navigate('/login', { replace: true });
    window.addEventListener(AUTH_EXPIRED_EVENT, onExpired);
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, onExpired);
  }, [navigate]);

  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        element={
          <RequireAuth>
            <AppShell />
          </RequireAuth>
        }
      >
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/projects" element={<ProjectsPage />} />
        <Route path="/self-service" element={<SelfServicePage />} />
        <Route path="/alerts" element={<AlertsPage />} />
        <Route path="/monitoring" element={<MonitoringPage />} />
        <Route path="/source-control" element={<SourceControlPage />} />
        <Route path="/pipelines" element={<PipelinesPage />} />
        <Route path="/builds" element={<BuildsPage />} />
        <Route path="/logs" element={<LogsPage />} />
        <Route path="/containers" element={<ContainersPage />} />
        <Route path="/registry" element={<RegistryPage />} />
        <Route path="/deployments" element={<DeploymentsPage />} />
        <Route path="/releases" element={<ReleasesPage />} />
        <Route path="/rollback" element={<RollbackPage />} />
        <Route path="/security" element={<SecurityPage />} />
        <Route path="/infrastructure" element={<InfrastructurePage />} />
        <Route path="/backup" element={<BackupPage />} />
        <Route path="/users" element={<UsersPage />} />
        <Route path="/audit" element={<AuditPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        {allNavItems
          .filter((item) => !implementedPaths.has(item.path))
          .map((item) => (
            <Route
              key={item.path}
              path={item.path}
              element={<ModulePage title={item.label} description={item.description} />}
            />
          ))}
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
