import { NavLink } from 'react-router-dom';
import { PanelLeftClose, PanelLeftOpen } from 'lucide-react';
import { navGroups } from './navigation';
import { Logo } from './Logo';

interface SidebarProps {
  collapsed: boolean;
  mobileOpen?: boolean;
  onToggle: () => void;
  onNavigate?: () => void;
}

export function Sidebar({
  collapsed,
  mobileOpen = false,
  onToggle,
  onNavigate,
}: SidebarProps) {
  // On mobile the drawer always shows labels, even if the desktop rail was collapsed.
  const compact = collapsed && !mobileOpen;

  return (
    <aside
      id="sidebar"
      className={`sidebar ${collapsed ? 'sidebar-collapsed' : ''} ${mobileOpen ? 'sidebar-mobile-open' : ''}`.trim()}
    >
      <div className="sidebar-brand">
        <Logo compact={compact} />
      </div>

      <nav className="sidebar-nav" aria-label="Main navigation">
        {navGroups.map((group) => (
          <div className="nav-group" key={group.label}>
            {!compact && <div className="nav-group-label">{group.label}</div>}
            {group.items.map((item) => (
              <NavLink
                key={item.path}
                to={item.path}
                title={compact ? item.label : undefined}
                onClick={onNavigate}
                className={({ isActive }) => `nav-item ${isActive ? 'nav-item-active' : ''}`.trim()}
              >
                <item.icon size={17} aria-hidden />
                {!compact && <span>{item.label}</span>}
              </NavLink>
            ))}
          </div>
        ))}
      </nav>

      <button
        className="sidebar-toggle"
        onClick={onToggle}
        aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        aria-expanded={!collapsed}
      >
        {collapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}
        {!collapsed && <span>Collapse</span>}
      </button>
    </aside>
  );
}
