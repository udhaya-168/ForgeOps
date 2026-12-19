import { Navigate, Route, Routes } from 'react-router-dom';
import { AppShell } from './components/layout/AppShell';
import { allNavItems } from './components/layout/navigation';
import { DashboardPage } from './pages/DashboardPage';
import { ModulePage } from './pages/ModulePage';
import { NotFoundPage } from './pages/NotFoundPage';
import { LoginPage } from './pages/LoginPage';
import { AlertsPage } from './pages/AlertsPage';
import { MonitoringPage } from './pages/MonitoringPage';
import { SourceControlPage } from './pages/SourceControlPage';

export function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<Navigate to="/login" replace />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/alerts" element={<AlertsPage />} />
        <Route path="/monitoring" element={<MonitoringPage />} />
        <Route path="/source-control" element={<SourceControlPage />} />
        {allNavItems
          .filter((item) => item.path !== '/dashboard' && item.path !== '/alerts' && item.path !== '/monitoring' && item.path !== '/source-control')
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
