import { useId } from 'react';

/**
 * Original Tempo cadence mark: three calibrated timing bars intersecting a
 * precision datum line, expressing rhythm, momentum, and right-time action.
 */
export function TempoMark({ size = 28 }: { size?: number }) {
  const gradId = useId();
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      aria-hidden="true"
      className="shrink-0"
    >
      <defs>
        <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#D8CCFE" />
          <stop offset="55%" stopColor="#A78BFA" />
          <stop offset="100%" stopColor="#7C3AED" />
        </linearGradient>
      </defs>
      <rect
        x="1"
        y="1"
        width="30"
        height="30"
        rx="7.5"
        fill="#12111D"
        stroke="#5B38B8"
        strokeWidth="1.25"
      />
      <line
        x1="5"
        y1="16"
        x2="27"
        y2="16"
        stroke="#A78BFA"
        strokeOpacity="0.32"
        strokeWidth="1"
      />
      <rect x="7" y="13" width="3.2" height="10" rx="1.6" fill="#7C6BA8" />
      <rect x="14.2" y="6.8" width="3.6" height="18.4" rx="1.8" fill={`url(#${gradId})`} />
      <rect x="21.8" y="10.2" width="3.2" height="11.6" rx="1.6" fill="#A78BFA" />
    </svg>
  );
}
