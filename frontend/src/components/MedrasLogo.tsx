import React, { useId } from "react";

interface MedrasLogoProps {
  size?: number;
  showText?: boolean;
  subtitle?: string;
}

/**
 * Original MEDRAS AI brand mark — editorial rounded pill, electric-blue +
 * teal acoustic resonance pulse, and clean Riven healthcare typography.
 * Uses unique SVG gradient IDs per instance so hidden responsive logos never clip mobile fills.
 */
export function MedrasLogo({
  size = 38,
  showText = true,
  subtitle = "by Riven",
}: MedrasLogoProps) {
  const uid = useId().replace(/:/g, "");
  const gradId = `medrasLogoGrad-${uid}`;

  return (
    <span className="inline-flex items-center gap-2.5">
      <svg
        width={size}
        height={size}
        viewBox="0 0 64 64"
        fill="none"
        aria-hidden="true"
        className="shrink-0"
      >
        <defs>
          <linearGradient id={gradId} x1="8" y1="6" x2="58" y2="58" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#0047DF" />
            <stop offset="55%" stopColor="#087F78" />
            <stop offset="100%" stopColor="#EADBF8" />
          </linearGradient>
        </defs>
        <rect
          x="3"
          y="3"
          width="58"
          height="58"
          rx="18"
          fill={`url(#${gradId})`}
        />
        <circle cx="32" cy="32" r="21" stroke="#FAFAE9" strokeOpacity="0.28" strokeWidth="1.5" />
        <rect x="19" y="27" width="3.5" height="10" rx="1.75" fill="#FAFAE9" fillOpacity="0.92" />
        <rect x="24.8" y="21" width="3.5" height="22" rx="1.75" fill="#FFE46B" />
        <rect x="30.5" y="16" width="3.8" height="32" rx="1.9" fill="#FAFAE9" />
        <rect x="36.5" y="22" width="3.5" height="20" rx="1.75" fill="#FFE46B" />
        <rect x="42.2" y="27" width="3.5" height="10" rx="1.75" fill="#FAFAE9" fillOpacity="0.92" />
      </svg>
      {showText && (
        <span className="flex flex-col leading-none whitespace-nowrap">
          <span className="text-base font-extrabold tracking-tight sm:text-lg">
            MEDRAS <span className="editorial-italic font-normal text-electric">AI</span>
          </span>
          {subtitle && (
            <span className="mt-0.5 font-mono text-[10px] font-medium uppercase tracking-widest text-inkMuted">
              {subtitle}
            </span>
          )}
        </span>
      )}
    </span>
  );
}
