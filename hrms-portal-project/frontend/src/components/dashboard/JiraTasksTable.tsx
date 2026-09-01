"use client";

import { useCallback } from "react";
import { api } from "@/lib/api";
import type { JiraTicket } from "@/lib/types";
import { useApiData } from "./useApiData";
import { DsCard, StatusPill, Skeleton } from "@/components/shell/ui";

function statusTone(status: string): "info" | "success" | "neutral" {
  const s = (status || "").toLowerCase();
  if (s === "done" || s === "closed" || s === "resolved") return "success";
  if (s === "in progress" || s.includes("progress")) return "info";
  return "neutral";
}

/** Full-width Jira tasks table using the real /jira/tickets API. */
export function JiraTasksTable() {
  const fetcher = useCallback(() => api.get<JiraTicket[]>("/jira/tickets"), []);
  const { data, loading, error, reload } = useApiData(fetcher);

  return (
    <DsCard
      title="Jira Tasks"
      action={
        <a
          href="https://byteridge-team-gaurav.atlassian.net"
          target="_blank"
          rel="noopener noreferrer"
          className="ds-link"
        >
          Open in Jira ↗
        </a>
      }
      bodyClassName="px-0 pb-0"
    >
      {loading ? (
        <div className="space-y-2 px-5 pb-5">
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-10 w-full" />
        </div>
      ) : error ? (
        <p className="px-5 pb-5 text-sm text-[var(--text-secondary)]">
          Unable to load Jira tasks. <button onClick={reload} className="ds-link">Retry</button>
        </p>
      ) : !data || data.length === 0 ? (
        <p className="px-5 pb-5 py-4 text-center text-sm text-[var(--text-secondary)]">
          No pending Jira tasks.
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-y" style={{ borderColor: "var(--border)" }}>
                <Th>Key</Th>
                <Th>Title</Th>
                <Th>Status</Th>
                <Th>Sprint</Th>
              </tr>
            </thead>
            <tbody>
              {data.map((t) => (
                <tr
                  key={t.ticket_id}
                  className="border-b transition-colors hover:bg-[var(--accent-50)]"
                  style={{ borderColor: "var(--border)" }}
                >
                  <td className="px-5 py-3 whitespace-nowrap">
                    <span className="font-mono text-xs font-semibold" style={{ color: "var(--accent-500)" }}>
                      {t.ticket_id}
                    </span>
                  </td>
                  <td className="px-5 py-3 text-[var(--text-primary)]">{t.summary}</td>
                  <td className="px-5 py-3 whitespace-nowrap">
                    <StatusPill tone={statusTone(t.status)}>{t.status || "—"}</StatusPill>
                  </td>
                  <td className="px-5 py-3 whitespace-nowrap text-[var(--text-secondary)]">
                    {t.sprint_name || "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </DsCard>
  );
}

function Th({ children }: { children: React.ReactNode }) {
  return (
    <th className="px-5 py-2.5 text-left text-[11px] font-medium uppercase tracking-wide text-[var(--text-secondary)]">
      {children}
    </th>
  );
}
