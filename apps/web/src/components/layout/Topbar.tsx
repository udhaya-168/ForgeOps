import { useMemo, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Bell, ChevronRight, CircleUser, Search } from 'lucide-react';
import { ThemeSelector } from '../ui/ThemeSelector';
import { Dropdown, DropdownItem } from '../ui/navigation';
import { allNavItems } from './navigation';

export function Topbar() {
  const location = useLocation();
  const navigate = useNavigate();
  const [query, setQuery] = useState('');

  const current = allNavItems.find((item) => item.path === location.pathname);

  const results = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return [];
    return allNavItems
      .filter((item) => item.label.toLowerCase().includes(q) || item.description.toLowerCase().includes(q))
      .slice(0, 6);
  }, [query]);

  return (
    <header className="topbar">
      <nav className="breadcrumb" aria-label="Breadcrumb">
        <span className="breadcrumb-root">ForgeOps</span>
        <ChevronRight size={13} aria-hidden />
        <span className="breadcrumb-current">{current?.label ?? 'Dashboard'}</span>
      </nav>

      <div className="topbar-search">
        <Search size={15} aria-hidden />
        <input
          type="search"
          placeholder="Search modules…"
          aria-label="Search modules"
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
            /* istanbul ignore next -- navigation only on explicit click */
          }}
          onKeyDown={(event) => {
            if (event.key === 'Enter' && results[0]) {
              navigate(results[0].path);
              setQuery('');
            }
          }}
        />
        {results.length > 0 && (
          <div className="search-results" role="listbox">
            {results.map((item) => (
              <button
                key={item.path}
                className="search-result"
                role="option"
                aria-selected={false}
                onClick={() => {
                  navigate(item.path);
                  setQuery('');
                }}
              >
                <item.icon size={14} aria-hidden />
                <span>{item.label}</span>
              </button>
            ))}
          </div>
        )}
      </div>

      <div className="topbar-right">
        <span className="health-indicator" title="Services run locally">
          <span className="dot dot-success" aria-hidden />
          Local
        </span>

        <Dropdown label={<Bell size={16} aria-label="Notifications" />} align="right">
          <div className="dropdown-empty">No notifications yet.</div>
        </Dropdown>

        <ThemeSelector />

        <Dropdown label={<CircleUser size={18} aria-label="Account" />} align="right">
          <DropdownItem>Profile</DropdownItem>
          <DropdownItem onClick={() => navigate('/settings')}>Settings</DropdownItem>
        </Dropdown>
      </div>
    </header>
  );
}
