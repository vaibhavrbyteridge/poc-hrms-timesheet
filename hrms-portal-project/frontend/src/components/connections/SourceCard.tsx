"use client";

import type { ReactNode } from "react";
import { Card } from "@/components/ui/Card";

export type ConnectionState = "connected" | "ready" | "disconnected" | "loading" | "error";

const statusStyles: Record<ConnectionState, { label: string; className: string; dot: string }> = {
  connected: {
    label: "CONNECTED",
    className:
      "border-emerald-500/30 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400",
    dot: "bg-emerald-500",
  },
  ready: {
    label: "READY",
    className:
      "border-emerald-500/30 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400",
    dot: "bg-emerald-500",
  },
  disconnected: {
    label: "NOT CONNECTED",
    className:
      "border-gray-300 bg-gray-100 text-gray-600 dark:border-navy-700 dark:bg-navy-800 dark:text-gray-400",
    dot: "bg-gray-400",
  },
  loading: {
    label: "CHECKING…",
    className:
      "border-gray-300 bg-gray-100 text-gray-500 dark:border-navy-700 dark:bg-navy-800 dark:text-gray-400",
    dot: "bg-gray-400 animate-pulse",
  },
  error: {
    label: "ERROR",
    className: "border-red-500/30 bg-red-500/10 text-red-600 dark:text-red-400",
    dot: "bg-red-500",
  },
};

interface Stat {
  value: string | number;
  label: string;
}

/**
 * A single data-source / connection card, matching the reference layout:
 * icon + title + subtitle, a status pill, a couple of stats, a "last sync"
 * line, and a row of action buttons.
 */
export function SourceCard({
  icon,
  title,
  subtitle,
  status,
  description,
  stats,
  lastSync,
  children,
}: {
  icon: ReactNode;
  title: string;
  subtitle: string;
  status: ConnectionState;
  description?: ReactNode;
  stats?: Stat[];
  lastSync?: string;
  children?: ReactNode; // action buttons row
}) {
  const s = statusStyles[status];

  return (
    <Card className="flex flex-col p-5">
      {/* Header: icon + title + status pill */}
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-3 min-w-0">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center overflow-hidden rounded-lg bg-gray-100 text-gray-700 dark:bg-navy-800 dark:text-gray-200">
            {icon}
          </span>
          <div className="min-w-0">
            <h3 className="text-sm font-semibold text-gray-900 dark:text-white truncate">
              {title}
            </h3>
            <p className="text-xs text-gray-500 dark:text-gray-400 truncate">{subtitle}</p>
          </div>
        </div>
        <span
          className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-semibold whitespace-nowrap ${s.className}`}
        >
          <span className={`h-1.5 w-1.5 rounded-full ${s.dot}`} />
          {s.label}
        </span>
      </div>

      {/* Description */}
      {description && (
        <div className="mt-4 text-sm text-gray-600 dark:text-gray-300">{description}</div>
      )}

      {/* Stats */}
      {stats && stats.length > 0 && (
        <div className="mt-4 flex flex-wrap gap-x-6 gap-y-2">
          {stats.map((st) => (
            <div key={st.label} className="text-sm">
              <span className="font-semibold text-gray-900 dark:text-white">{st.value}</span>{" "}
              <span className="text-gray-500 dark:text-gray-400">{st.label}</span>
            </div>
          ))}
        </div>
      )}

      {/* Last sync */}
      {lastSync !== undefined && (
        <p className="mt-3 text-xs text-gray-400 dark:text-gray-500">Last sync: {lastSync}</p>
      )}

      {/* Actions */}
      {children && (
        <div className="mt-auto pt-4 flex flex-wrap gap-2 border-t border-gray-100 dark:border-navy-800 mt-4">
          {children}
        </div>
      )}
    </Card>
  );
}
