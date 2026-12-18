import React from "react";

interface KarmaLogoProps {
  size?: number;
  compact?: boolean;
  monochrome?: boolean;
  animated?: boolean;
  className?: string;
}

/**
 * Custom KARMA AI emblem fusing:
 * - Stylized K anchor stroke
 * - Voice waveform bars on left stem
 * - Connected evidence nodes at vertices
 * - Verification check inflection on upper-right arm
 */
export function KarmaLogo({
  size = 32,
  compact = false,
  monochrome = false,
  animated = false,
  className = "",
}: KarmaLogoProps) {
  const primary = monochrome ? "currentColor" : "var(--accent-primary, #32D6BE)";
  const secondary = monochrome ? "currentColor" : "var(--accent-secondary, #5B8CFF)";

  return (
    <div className={`inline-flex items-center gap-2.5 select-none ${className}`}>
      <svg
        width={size}
        height={size}
        viewBox="0 0 40 40"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
        className={animated ? "animate-pulse" : ""}
      >
        <rect
          x="2"
          y="2"
          width="36"
          height="36"
          rx="10"
          fill="var(--bg-elevated, #131E2B)"
          stroke="var(--border-default, #263444)"
          strokeWidth="1.5"
        />
        {/* Voice waveform vertical K stem */}
        <line x1="12" y1="11" x2="12" y2="29" stroke={primary} strokeWidth="2.6" strokeLinecap="round" />
        <line x1="8" y1="16" x2="8" y2="24" stroke={secondary} strokeWidth="2" strokeLinecap="round" opacity="0.85" />
        {/* Upper K arm + verification check inflection */}
        <path
          d="M12 20L19 20L28 11"
          stroke={primary}
          strokeWidth="2.6"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        {/* Lower K evidence branch */}
        <path
          d="M17.5 20L27 29"
          stroke={secondary}
          strokeWidth="2.6"
          strokeLinecap="round"
        />
        {/* Connected evidence nodes */}
        <circle cx="12" cy="11" r="2.2" fill={primary} />
        <circle cx="28" cy="11" r="2.3" fill={primary} />
        <circle cx="27" cy="29" r="2.2" fill={secondary} />
      </svg>
      {!compact && (
        <div className="flex flex-col leading-none">
          <span className="font-heading text-base font-bold tracking-tight text-[var(--text-primary)]">
            KARMA <span className="text-[var(--accent-primary)]">AI</span>
          </span>
          <span className="text-[10px] tracking-wider uppercase text-[var(--text-secondary)]">
            Field Reality Check
          </span>
        </div>
      )}
    </div>
  );
}
