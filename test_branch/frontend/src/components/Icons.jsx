import React from "react";

export function IconToothLogo({ size = 34 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 36 36" fill="none" aria-hidden="true">
      <rect width="36" height="36" rx="10" fill="var(--accent-soft)" />
      <path
        d="M12.5 10C10.5 10 9 11.8 9 14.2C9 18.5 11.2 25.5 13.5 25.5C15 25.5 15.8 21 18 21C20.2 21 21 25.5 22.5 25.5C24.8 25.5 27 18.5 27 14.2C27 11.8 25.5 10 23.5 10C21.5 10 20 11.2 18 11.2C16 11.2 14.5 10 12.5 10Z"
        stroke="var(--accent)"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        fill="var(--bg-card)"
      />
    </svg>
  );
}

export function IconUsers({ size = 18 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="9" cy="8" r="3.5" />
      <path d="M2.5 19.5c0-3.3 2.9-5.5 6.5-5.5s6.5 2.2 6.5 5.5" />
      <circle cx="17" cy="9" r="2.5" />
      <path d="M17.5 14c2.3.4 4 2 4 4.5" />
    </svg>
  );
}

export function IconMail({ size = 18 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <rect x="3" y="5" width="18" height="14" rx="2.5" />
      <path d="M3.5 6.5L12 13l8.5-6.5" />
    </svg>
  );
}

export function IconHeadset({ size = 16 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M4 13v-1a8 8 0 0 1 16 0v1" />
      <rect x="3" y="13" width="3.5" height="6" rx="1.5" />
      <rect x="17.5" y="13" width="3.5" height="6" rx="1.5" />
      <path d="M20 19a3 3 0 0 1-3 3h-3" />
    </svg>
  );
}

export function IconCrown({ size = 14 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="var(--vip-crown)" stroke="var(--vip-crown-stroke)" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M3 18h18l-1.5-10-4.5 4-3-6-3 6-4.5-4L3 18z" />
      <path d="M4 21h16" />
    </svg>
  );
}

export function IconRuble({ size = 20 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M8 4h6a4 4 0 0 1 0 8H8V4z" />
      <path d="M8 12v8" />
      <path d="M6 15h8" />
    </svg>
  );
}

export function IconReturnCycle({ size = 20 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M21 12a9 9 0 0 0-15.5-6.3L3 8" />
      <path d="M3 3v5h5" />
      <path d="M3 12a9 9 0 0 0 15.5 6.3L21 16" />
      <path d="M16 16h5v5" />
    </svg>
  );
}

export function IconSparkle({ size = 15 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3z" />
      <path d="M19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8L19 16z" />
    </svg>
  );
}

export function IconSearch({ size = 16 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="11" cy="11" r="7" />
      <path d="M20 20l-3.5-3.5" />
    </svg>
  );
}

export function IconPlus({ size = 15 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" aria-hidden="true">
      <path d="M12 5v14M5 12h14" />
    </svg>
  );
}

export function IconCopy({ size = 15 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <rect x="9" y="9" width="11" height="11" rx="2" />
      <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
    </svg>
  );
}

export function IconCheck({ size = 15 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M5 12.5l4.5 4.5L19 7.5" />
    </svg>
  );
}

export function IconCheckCircle({ size = 16 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="12" cy="12" r="9" />
      <path d="M8.5 12.5l2.5 2.5 4.5-5" />
    </svg>
  );
}

export function IconAlertTriangle({ size = 16 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M10.3 3.9L2.2 18a2 2 0 0 0 1.7 3h16.2a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z" />
      <path d="M12 9v4M12 17h.01" />
    </svg>
  );
}

export function IconPhoneMissed({ size = 16 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.8 19.8 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.12 4.18 2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.12.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.34 1.85.58 2.81.7A2 2 0 0 1 22 16.92z" />
      <path d="M16 3l5 5M21 3l-5 5" />
    </svg>
  );
}

export function IconRefresh({ size = 15 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
      <path d="M3 3v5h5" />
      <path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16" />
      <path d="M16 16h5v5" />
    </svg>
  );
}

export function IconShield({ size = 17 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
    </svg>
  );
}

export function IconClose({ size = 15 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.1" strokeLinecap="round" aria-hidden="true">
      <path d="M18 6L6 18M6 6l12 12" />
    </svg>
  );
}

export function IconArrowRight({ size = 15 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M5 12h14M13 6l6 6-6 6" />
    </svg>
  );
}

export function IconClock({ size = 15 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3.5 2" />
    </svg>
  );
}

export function GlyphHome({ size = 22 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 28 28" fill="none" aria-hidden="true" style={{ overflow: "visible", flexShrink: 0 }}>
      <defs>
        <linearGradient id="g-home" x1="3" y1="3" x2="25" y2="25" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#6ee7b7" />
          <stop offset="100%" stopColor="#38bdf8" />
        </linearGradient>
        <linearGradient id="g-glass-sheen" x1="4" y1="3" x2="22" y2="22" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#ffffff" stopOpacity="0.55" />
          <stop offset="48%" stopColor="#ffffff" stopOpacity="0.08" />
          <stop offset="100%" stopColor="#ffffff" stopOpacity="0.22" />
        </linearGradient>
      </defs>
      <path d="M4 13.5L14 5l10 8.5v9.5a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-9.5z" fill="url(#g-home)" opacity="0.42" transform="translate(-1.5,-1)" style={{ filter: "blur(3px)" }} />
      <path d="M4.5 13.5L14 5l9.5 8.5V22a2 2 0 0 1-2 2H17v-5.5a3 3 0 0 0-6 0V24H6.5a2 2 0 0 1-2-2v-8.5z" fill="url(#g-home)" fillOpacity="0.76" stroke="rgba(255,255,255,0.82)" strokeWidth="1.05" strokeLinejoin="round" />
      <path d="M5.5 13.5L14 6.1l8.5 7.4V17c-4-2.4-12-2.4-17 0v-3.5z" fill="url(#g-glass-sheen)" />
    </svg>
  );
}

export function GlyphClients({ size = 22 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 28 28" fill="none" aria-hidden="true" style={{ overflow: "visible", flexShrink: 0 }}>
      <defs>
        <linearGradient id="g-clients" x1="2" y1="4" x2="26" y2="25" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#93c5fd" />
          <stop offset="100%" stopColor="#3b82f6" />
        </linearGradient>
      </defs>
      <g opacity="0.42" transform="translate(-1.5,-1)" style={{ filter: "blur(3px)" }}>
        <circle cx="11" cy="9" r="4" fill="url(#g-clients)" />
        <path d="M3.5 23c0-4.2 3.3-7 7.5-7s7.5 2.8 7.5 7H3.5z" fill="url(#g-clients)" />
      </g>
      <circle cx="11" cy="9" r="4" fill="url(#g-clients)" fillOpacity="0.78" stroke="rgba(255,255,255,0.82)" strokeWidth="1.05" />
      <circle cx="19.5" cy="10.5" r="3" fill="url(#g-clients)" fillOpacity="0.65" stroke="rgba(255,255,255,0.7)" strokeWidth="0.9" />
      <path d="M3.5 23.5c0-4.2 3.3-7 7.5-7s7.5 2.8 7.5 7a1 1 0 0 1-1 1h-13a1 1 0 0 1-1-1z" fill="url(#g-clients)" fillOpacity="0.76" stroke="rgba(255,255,255,0.82)" strokeWidth="1.05" />
      <path d="M19.2 16.8c3.1.5 5.3 2.4 5.3 5.5a1 1 0 0 1-1 1h-3.6" fill="url(#g-clients)" fillOpacity="0.62" stroke="rgba(255,255,255,0.65)" strokeWidth="0.9" />
      <circle cx="9.8" cy="7.8" r="1.4" fill="#ffffff" fillOpacity="0.45" />
    </svg>
  );
}

export function GlyphMailings({ size = 22 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 28 28" fill="none" aria-hidden="true" style={{ overflow: "visible", flexShrink: 0 }}>
      <defs>
        <linearGradient id="g-mail" x1="3" y1="5" x2="25" y2="23" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#5eead4" />
          <stop offset="100%" stopColor="#60a5fa" />
        </linearGradient>
      </defs>
      <rect x="3" y="6" width="22" height="16" rx="4.5" fill="url(#g-mail)" opacity="0.42" transform="translate(-1.5,-1)" style={{ filter: "blur(3px)" }} />
      <rect x="3" y="6" width="22" height="16" rx="4.5" fill="url(#g-mail)" fillOpacity="0.76" stroke="rgba(255,255,255,0.85)" strokeWidth="1.05" />
      <path d="M4 10.5C4 8 5.8 7 8 7h12c2.2 0 4 1 4 3.5L14 15.2 4 10.5z" fill="#ffffff" fillOpacity="0.22" />
      <path d="M5.5 8.5L14 15l8.5-6.5" stroke="#ffffff" strokeOpacity="0.95" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function GlyphSettings({ size = 22 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 28 28" fill="none" aria-hidden="true" style={{ overflow: "visible", flexShrink: 0 }}>
      <defs>
        <linearGradient id="g-set" x1="4" y1="4" x2="24" y2="24" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#a7f3d0" />
          <stop offset="100%" stopColor="#60a5fa" />
        </linearGradient>
        <mask id="m-gear-hole">
          <rect width="28" height="28" fill="#ffffff" />
          <circle cx="14" cy="14" r="3.6" fill="#000000" />
        </mask>
      </defs>
      <circle cx="14" cy="14" r="9.5" fill="url(#g-set)" opacity="0.38" transform="translate(-1,-1)" style={{ filter: "blur(3px)" }} />
      <g mask="url(#m-gear-hole)">
        <rect x="12.1" y="3" width="3.8" height="22" rx="1.6" fill="url(#g-set)" fillOpacity="0.78" />
        <rect x="12.1" y="3" width="3.8" height="22" rx="1.6" fill="url(#g-set)" fillOpacity="0.78" transform="rotate(45 14 14)" />
        <rect x="12.1" y="3" width="3.8" height="22" rx="1.6" fill="url(#g-set)" fillOpacity="0.78" transform="rotate(90 14 14)" />
        <rect x="12.1" y="3" width="3.8" height="22" rx="1.6" fill="url(#g-set)" fillOpacity="0.78" transform="rotate(135 14 14)" />
        <circle cx="14" cy="14" r="7.4" fill="url(#g-set)" fillOpacity="0.82" stroke="rgba(255,255,255,0.85)" strokeWidth="1.05" />
        <ellipse cx="12" cy="10.5" rx="4.2" ry="2.2" fill="#ffffff" fillOpacity="0.28" transform="rotate(-25 12 10.5)" />
      </g>
      <circle cx="14" cy="14" r="3.6" fill="none" stroke="rgba(255,255,255,0.85)" strokeWidth="1.05" />
    </svg>
  );
}

export function GlyphCategory({ categoryKey, size = 22 }) {
  const palettes = {
    vip: ["#fde047", "#f59e0b"],
    GINGIVA_FORMER: ["#6ee7b7", "#14b8a6"],
    CROWN_SCAN: ["#7dd3fc", "#3b82f6"],
    HYGIENE_RECALL: ["#5eead4", "#0ea5e9"],
    ROUTINE_CHECKUP: ["#86efac", "#22c55e"],
    all_open: ["#67e8f9", "#60a5fa"],
    declined: ["#f9a8d4", "#ec4899"],
  };
  const [c1, c2] = palettes[categoryKey] || palettes.all_open;
  const gid = `g-cat-${categoryKey}`;
  return (
    <svg width={size} height={size} viewBox="0 0 28 28" fill="none" aria-hidden="true" style={{ overflow: "visible", flexShrink: 0 }}>
      <defs>
        <linearGradient id={gid} x1="3" y1="3" x2="25" y2="25" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor={c1} />
          <stop offset="100%" stopColor={c2} />
        </linearGradient>
      </defs>
      <path d="M5 9.5C5 6.5 7.5 4 11 4c3 0 5 2.2 7.5 1.2C21.2 4 24 6.8 24 10.5c0 4.5-3 6.5-2.5 9.8.4 2.8-2 4.7-4.8 4.2-2.8-.5-4.5-2.4-7-1.5C6.8 24 4.2 21.6 4.6 18.2 5 14.8 5 12.5 5 9.5z" fill={`url(#${gid})`} opacity="0.42" transform="translate(-1.5,-1)" style={{ filter: "blur(3px)" }} />
      {categoryKey === "vip" ? (
        <path d="M4.5 21h19l-1.6-11.5-4.8 4.4L14 6.5l-3.1 7.4-4.8-4.4L4.5 21z" fill={`url(#${gid})`} fillOpacity="0.80" stroke="rgba(255,255,255,0.85)" strokeWidth="1.05" strokeLinejoin="round" />
      ) : categoryKey === "declined" ? (
        <path d="M14 23.5S5 17.8 5 11.2A5.2 5.2 0 0 1 14 7.8a5.2 5.2 0 0 1 9 3.4c0 6.6-9 12.3-9 12.3z" fill={`url(#${gid})`} fillOpacity="0.78" stroke="rgba(255,255,255,0.85)" strokeWidth="1.05" />
      ) : (
        <path d="M6 10c0-3.2 2.6-5.5 5.8-5.2 2.4.2 4.2 1.8 6.4 1.2 2.6-.7 5.2 1.3 5.3 4.3.1 3.4-2.1 5.6-1.7 8.4.4 2.7-1.9 5-4.6 4.6-2.4-.4-4.1-2-6.4-1.3-2.9.9-5.8-1.4-5.4-4.5C5.7 15 6 12.6 6 10z" fill={`url(#${gid})`} fillOpacity="0.78" stroke="rgba(255,255,255,0.85)" strokeWidth="1.05" />
      )}
      <ellipse cx="11.5" cy="9.5" rx="3.8" ry="1.8" fill="#ffffff" fillOpacity="0.30" transform="rotate(-25 11.5 9.5)" />
    </svg>
  );
}
