interface LogoProps {
  compact?: boolean;
}

/**
 * ForgeOps mark: a hexagonal "forge vessel" outline with an inner chevron
 * representing continuous delivery. Monochrome, geometric, theme-aware.
 */
export function Logo({ compact = false }: LogoProps) {
  return (
    <span className="logo" aria-label="ForgeOps">
      <svg viewBox="0 0 28 28" width="24" height="24" role="img" aria-hidden focusable="false">
        <path
          d="M14 2 26 9v10L14 26 2 19V9L14 2z"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
        />
        <path d="M9 9h6l5 5-5 5H9l5-5-5-5z" fill="currentColor" />
      </svg>
      {!compact && <span className="logo-word">ForgeOps</span>}
    </span>
  );
}
