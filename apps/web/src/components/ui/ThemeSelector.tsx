import { Monitor, Moon, Sun } from 'lucide-react';
import { useTheme, type ThemePreference } from '../../theme/ThemeProvider';

const OPTIONS: { value: ThemePreference; label: string; icon: typeof Sun }[] = [
  { value: 'dark', label: 'Dark theme', icon: Moon },
  { value: 'light', label: 'Light theme', icon: Sun },
  { value: 'system', label: 'System theme', icon: Monitor },
];

export function ThemeSelector({
  ariaLabel = 'Theme',
}: {
  ariaLabel?: string;
} = {}) {
  const { preference, setPreference } = useTheme();

  return (
    <div className="theme-selector" role="group" aria-label={ariaLabel}>
      {OPTIONS.map(({ value, label, icon: Icon }) => (
        <button
          key={value}
          className={`icon-btn ${preference === value ? 'icon-btn-active' : ''}`.trim()}
          aria-label={label}
          aria-pressed={preference === value}
          title={label}
          onClick={() => setPreference(value)}
        >
          <Icon size={15} />
        </button>
      ))}
    </div>
  );
}
