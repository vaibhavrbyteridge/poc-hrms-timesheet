"use client";

import type { ReactNode } from "react";

/* ------------------------------------------------------------------ */
/* Card                                                                */
/* ------------------------------------------------------------------ */
export function DsCard({
  title,
  action,
  children,
  className = "",
  bodyClassName = "",
}: {
  title?: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
  bodyClassName?: string;
}) {
  return (
    <section className={`ds-card ${className}`}>
      {(title || action) && (
        <div className="flex items-center justify-between px-5 pt-5 pb-3">
          {title && <h2 className="ds-card-title">{title}</h2>}
          {action}
        </div>
      )}
      <div className={`px-5 pb-5 ${title || action ? "" : "pt-5"} ${bodyClassName}`}>
        {children}
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ */
/* Status pill — icon + color + text (never color alone)               */
/* ------------------------------------------------------------------ */
type Tone = "success" | "warning" | "danger" | "info" | "neutral";

const toneStyles: Record<Tone, { bg: string; fg: string }> = {
  success: { bg: "rgba(30,142,78,0.12)", fg: "var(--success)" },
  warning: { bg: "rgba(180,83,9,0.12)", fg: "var(--warning)" },
  danger: { bg: "rgba(196,55,47,0.12)", fg: "var(--danger)" },
  info: { bg: "var(--accent-50)", fg: "var(--accent-500)" },
  neutral: { bg: "#EEF0F5", fg: "var(--text-secondary)" },
};

export function StatusPill({
  tone = "neutral",
  children,
  icon,
}: {
  tone?: Tone;
  children: ReactNode;
  icon?: ReactNode;
}) {
  const s = toneStyles[tone];
  return (
    <span
      className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium"
      style={{ background: s.bg, color: s.fg }}
    >
      {icon}
      {children}
    </span>
  );
}

/* ------------------------------------------------------------------ */
/* Alert banner (reusable)                                             */
/* ------------------------------------------------------------------ */
export function AlertBanner({
  tone = "danger",
  message,
  actionLabel,
  onAction,
  onDismiss,
}: {
  tone?: "danger" | "warning" | "success" | "info";
  message: string;
  actionLabel?: string;
  onAction?: () => void;
  onDismiss?: () => void;
}) {
  const map = {
    danger: { border: "var(--danger)", bg: "rgba(196,55,47,0.08)", fg: "var(--danger)" },
    warning: { border: "var(--warning)", bg: "rgba(180,83,9,0.08)", fg: "var(--warning)" },
    success: { border: "var(--success)", bg: "rgba(30,142,78,0.08)", fg: "var(--success)" },
    info: { border: "var(--accent-500)", bg: "var(--accent-50)", fg: "var(--accent-600)" },
  }[tone];

  return (
    <div
      role="alert"
      className="flex items-center gap-3 rounded-lg px-4"
      style={{
        minHeight: 48,
        background: map.bg,
        borderLeft: `4px solid ${map.border}`,
      }}
    >
      <svg viewBox="0 0 24 24" fill="none" stroke={map.fg} strokeWidth="2" className="h-5 w-5 shrink-0">
        <path d="M12 9v4m0 4h.01M10.3 3.9L2 18a2 2 0 001.7 3h16.6a2 2 0 001.7-3L13.7 3.9a2 2 0 00-3.4 0z" strokeLinejoin="round" />
      </svg>
      <span className="flex-1 text-sm" style={{ color: "var(--text-primary)" }}>
        {message}
      </span>
      {actionLabel && onAction && (
        <button onClick={onAction} className="ds-btn-outline h-8 text-xs">
          {actionLabel}
        </button>
      )}
      {onDismiss && (
        <button
          onClick={onDismiss}
          aria-label="Dismiss"
          className="text-[var(--text-secondary)] hover:text-[var(--text-primary)] p-1"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="h-4 w-4">
            <path d="M6 6l12 12M18 6L6 18" strokeLinecap="round" />
          </svg>
        </button>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Skeleton helpers                                                    */
/* ------------------------------------------------------------------ */
export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`animate-pulse rounded bg-[#EAECF2] ${className}`} />;
}
