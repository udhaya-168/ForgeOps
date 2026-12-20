import { useEffect, useState } from 'react';
import { Outlet } from 'react-router-dom';
import { Sidebar } from './Sidebar';
import { Topbar } from './Topbar';

const SIDEBAR_KEY = 'forgeops.sidebar';

export function AppShell() {
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem(SIDEBAR_KEY) === 'collapsed');
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  useEffect(() => {
    if (!mobileNavOpen) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setMobileNavOpen(false);
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [mobileNavOpen]);

  const toggle = () => {
    const next = !collapsed;
    setCollapsed(next);
    localStorage.setItem(SIDEBAR_KEY, next ? 'collapsed' : 'expanded');
  };

  return (
    <div className="shell">
      <Sidebar
        collapsed={collapsed}
        mobileOpen={mobileNavOpen}
        onToggle={toggle}
        onNavigate={() => setMobileNavOpen(false)}
      />
      {mobileNavOpen && (
        <div
          className="sidebar-backdrop"
          aria-hidden="true"
          onClick={() => setMobileNavOpen(false)}
        />
      )}
      <div className="shell-main">
        <Topbar
          navigationOpen={mobileNavOpen}
          onToggleNavigation={() => setMobileNavOpen((open) => !open)}
        />
        <main className="content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
