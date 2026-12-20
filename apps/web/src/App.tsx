import { useEffect, type ReactNode } from 'react';
import { Navigate, Route, Routes, useNavigate } from 'react-router-dom';
import { AppShell } from './components/layout/AppShell';
import { allNavItems } from './components/layout/navigation';
import { DashboardPage } from './pages/DashboardPage';
import { ModulePage } from './pages/ModulePage';
import { NotFoundPage } from './pages/NotFoundPage';
import { LoginPage } from './pages/LoginPage';
import { AlertsPage } from './pages/AlertsPage';
import { MonitoringPage } from './pages/MonitoringPage';
import { SourceControlPage } from './pages/SourceControlPage';
import { PipelinesPage } from './pages/PipelinesPage';
import { BuildsPage } from './pages/BuildsPage';
import { LogsPage } from './pages/LogsPage';
import { ContainersPage } from './pages/ContainersPage';
import { InfrastructurePage } from './pages/InfrastructurePage';
import { AUTH_EXPIRED_EVENT, getToken } from './lib/api';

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
        <Route path="/alerts" element={<AlertsPage />} />
        <Route path="/monitoring" element={<MonitoringPage />} />
        <Route path="/source-control" element={<SourceControlPage />} />
        <Route path="/pipelines" element={<PipelinesPage />} />
        <Route path="/builds" element={<BuildsPage />} />
        <Route path="/logs" element={<LogsPage />} />
        <Route path="/containers" element={<ContainersPage />} />
        <Route path="/infrastructure" element={<InfrastructurePage />} />
        {allNavItems
          .filter((item) => item.path !== '/dashboard' && item.path !== '/alerts' && item.path !== '/monitoring' && item.path !== '/source-control' && item.path !== '/pipelines' && item.path !== '/builds' && item.path !== '/logs' && item.path !== '/containers' && item.path !== '/infrastructure')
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
