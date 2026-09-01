"use client";

import { useCallback } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import type { PaginatedResult, TimesheetEntry } from "@/lib/types";
import { useApiData } from "./useApiData";
import { DsCard, StatusPill, Skeleton } from "@/components/shell/ui";

function todayStr() {
  return new Date().toISOString().split("T")[0];
}

function statusTone(status: string): "success" | "warning" | "info" | "neutral" {
  switch ((status || "").toLowerCase()) {
    case "approved":
      return "success";
    case "submitted":
      return "info";
    case "draft":
      return "neutral";
    default:
      return "neutral";
  }
}

/** Today's timesheet entries from the real /timesheets API. */
export function TodayEntriesCard() {
  const fetcher = useCallback(async () => {
    const today = todayStr();
    const res = await api.get<PaginatedResult<TimesheetEntry>>(
      `/timesheets?start_date=${today}&end_date=${today}`
    );
    return res.items;
  }, []);
  const { data, loading, error, reload } = useApiData(fetcher);

  return (
    <DsCard
      title="Today's Entries"
      action={
        data && data.length > 0 ? (
          <Link href="/timesheets" className="ds-link">View all</Link>
        ) : undefined
      }
    >
      {loading ? (
        <div className="space-y-2">
          <Skeleton className="h-9 w-full" />
          <Skeleton className="h-9 w-full" />
          <Skeleton className="h-9 w-2/3" />
        </div>
      ) : error ? (
        <p className="text-sm text-[var(--text-secondary)]">
          Unable to load entries. <button onClick={reload} className="ds-link">Retry</button>
        </p>
      ) : !data || data.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-8 text-center">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" className="h-8 w-8 text-[var(--text-secondary)] mb-3">
            <circle cx="12" cy="12" r="9" />
            <path d="M12 7v5l3 2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          <p className="text-sm text-[var(--text-secondary)] mb-3">No timesheet entries for today yet.</p>
          <Link href="/timesheets" className="ds-btn-primary">+ Log time</Link>
        </div>
      ) : (
        <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
          {data.map((e) => (
            <li key={e.id} className="flex items-center gap-3 py-2.5">
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  {e.jira_ref && (
                    <span className="font-mono text-xs font-medium" style={{ color: "var(--accent-500)" }}>
                      {e.jira_ref}
                    </span>
                  )}
                  <span className="text-sm text-[var(--text-primary)] truncate">{e.description}</span>
                </div>
              </div>
              <span className="text-sm font-semibold tabular-nums text-[var(--text-primary)]">
                {Number(e.hours).toFixed(2)}h
              </span>
              <StatusPill tone={statusTone(e.status)}>{e.status}</StatusPill>
            </li>
          ))}
        </ul>
      )}
    </DsCard>
  );
}
