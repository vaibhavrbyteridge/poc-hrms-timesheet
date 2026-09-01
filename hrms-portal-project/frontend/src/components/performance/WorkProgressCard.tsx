"use client";

import { useState } from "react";
import { DsCard, StatusPill, Skeleton } from "@/components/shell/ui";
import type { CombinedProgress, JiraTicket, KPIQuarterWithProgress } from "@/lib/types";
import { ProgressBar } from "./charts";

type Tab = "jira" | "kpi";

function metric(label: string, value: string) {
  return (
    <div>
      <div className="text-lg font-semibold tabular-nums" style={{ color: "var(--text-primary)" }}>
        {value}
      </div>
      <div className="text-xs" style={{ color: "var(--text-secondary)" }}>
        {label}
      </div>
    </div>
  );
}

function jiraTone(status: string): "success" | "warning" | "danger" | "neutral" {
  if (status === "On Track") return "success";
  if (status === "At Risk") return "warning";
  if (status === "Behind") return "danger";
  return "neutral";
}

const DONE = new Set(["done", "closed", "resolved"]);

export function WorkProgressCard({
  combined,
  tickets,
  ticketsLoading,
  kpiData,
  kpiLoading,
  isManager,
  onManageKPIs,
  dashboardLoading,
}: {
  combined: CombinedProgress | null;
  tickets: JiraTicket[];
  ticketsLoading: boolean;
  kpiData: KPIQuarterWithProgress | null;
  kpiLoading: boolean;
  isManager: boolean;
  onManageKPIs: () => void;
  dashboardLoading: boolean;
}) {
  const [tab, setTab] = useState<Tab>("jira");

  const jira = combined?.jira;
  const completed = tickets.filter((t) => DONE.has(t.status.toLowerCase()));
  const pending = tickets.filter((t) => !DONE.has(t.status.toLowerCase()));

  const tabBtn = (t: Tab, label: string) => {
    const active = tab === t;
    return (
      <button
        onClick={() => setTab(t)}
        className="px-3 py-1.5 text-sm font-medium rounded-md transition-all"
        style={{
          background: active ? "var(--surface)" : "transparent",
          color: active ? "var(--text-primary)" : "var(--text-secondary)",
          boxShadow: active ? "var(--card-shadow)" : "none",
        }}
      >
        {label}
      </button>
    );
  };

  const tabs = (
    <div className="flex items-center rounded-full p-1" style={{ background: "#EEF0F5", border: "1px solid var(--border)" }}>
      {tabBtn("jira", "Jira")}
      {tabBtn("kpi", "KPI")}
    </div>
  );

  return (
    <DsCard title="Work Progress" action={tabs}>
      <p className="mb-3 text-xs" style={{ color: "var(--text-secondary)" }}>
        {tab === "jira"
          ? "Your currently assigned Jira tickets (not period-scoped)."
          : "Your KPIs for the active quarter (not period-scoped)."}
      </p>
      {tab === "jira" ? (
        dashboardLoading ? (
          <div className="space-y-4">
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-32 w-full" />
          </div>
        ) : (
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <StatusPill tone={jiraTone(jira?.status ?? "")}>
                {jira && (jira.tasks_assigned > 0 || jira.story_points_total > 0) ? jira.status : "No Data"}
              </StatusPill>
            </div>

            <div className="grid grid-cols-3 gap-3 sm:grid-cols-6">
              {metric("Assigned", `${jira?.tasks_assigned ?? 0}`)}
              {metric("Completed", `${jira?.tasks_completed ?? 0}`)}
              {metric("Pending", `${(jira?.tasks_assigned ?? 0) - (jira?.tasks_completed ?? 0)}`)}
              {metric("Completion", `${Math.round(jira?.completion_rate ?? 0)}%`)}
              {metric("SP Assigned", `${jira?.story_points_total ?? 0}`)}
              {metric("SP Completed", `${jira?.story_points_completed ?? 0}`)}
            </div>

            {/* Completion progress bar (replaces redundant mini bar chart) */}
            <ProgressBar
              value={jira?.tasks_completed ?? 0}
              max={Math.max(jira?.tasks_assigned ?? 0, 1)}
              color="var(--success)"
            />

            {/* Task lists */}
            {ticketsLoading ? (
              <Skeleton className="h-24 w-full" />
            ) : (
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <TicketList title="Completed" tickets={completed} tone="success" />
                <TicketList title="Pending" tickets={pending} tone="neutral" />
              </div>
            )}
          </div>
        )
      ) : (
        // KPI tab
        kpiLoading ? (
          <div className="space-y-3">
            <Skeleton className="h-16 w-full" />
            {[0, 1, 2].map((i) => (
              <Skeleton key={i} className="h-8 w-full" />
            ))}
          </div>
        ) : !kpiData || kpiData.total_kpis === 0 ? (
          <div className="py-8 text-center">
            <p className="text-sm" style={{ color: "var(--text-secondary)" }}>
              No KPIs configured for this period.
            </p>
            {isManager && (
              <button onClick={onManageKPIs} className="ds-btn-outline mt-3 h-8 text-xs">
                Manage KPIs
              </button>
            )}
          </div>
        ) : (
          <div className="space-y-4">
            <div className="grid grid-cols-4 gap-4">
              {metric("Total KPIs", `${kpiData.total_kpis}`)}
              {metric("Completed", `${kpiData.completed_kpis}`)}
              {metric("Mandatory", `${kpiData.mandatory_completed}/${kpiData.mandatory_count}`)}
              {metric("Days Left", `${daysLeft(kpiData.end_date)}`)}
            </div>

            <ul className="space-y-3">
              {kpiData.kpis.map((k) => (
                <li key={k.id}>
                  <div className="mb-1 flex items-center justify-between gap-2 text-sm">
                    <span className="flex items-center gap-2" style={{ color: "var(--text-primary)" }}>
                      {k.title}
                      {k.is_mandatory && <StatusPill tone="info">Mandatory</StatusPill>}
                    </span>
                    <span className="tabular-nums" style={{ color: "var(--text-secondary)" }}>
                      {k.is_completed ? "100%" : "0%"}
                    </span>
                  </div>
                  <ProgressBar
                    value={k.is_completed ? 1 : 0}
                    max={1}
                    color={k.is_completed ? "var(--success)" : "var(--accent-500)"}
                  />
                </li>
              ))}
            </ul>
          </div>
        )
      )}
    </DsCard>
  );
}

function daysLeft(endDate: string): number {
  const end = new Date(endDate + "T00:00:00");
  const now = new Date();
  const diff = Math.ceil((end.getTime() - now.getTime()) / (1000 * 60 * 60 * 24));
  return Math.max(0, diff);
}

function TicketList({
  title,
  tickets,
  tone,
}: {
  title: string;
  tickets: JiraTicket[];
  tone: "success" | "neutral";
}) {
  const [showAll, setShowAll] = useState(false);
  const visible = showAll ? tickets : tickets.slice(0, 5);
  return (
    <div>
      <div className="mb-2 flex items-center gap-2">
        <StatusPill tone={tone}>{title}</StatusPill>
        <span className="text-xs tabular-nums" style={{ color: "var(--text-secondary)" }}>
          {tickets.length}
        </span>
      </div>
      {tickets.length === 0 ? (
        <p className="text-xs" style={{ color: "var(--text-secondary)" }}>
          None
        </p>
      ) : (
        <ul className="space-y-1.5">
          {visible.map((t) => (
            <li key={t.ticket_id} className="text-xs" style={{ color: "var(--text-primary)" }}>
              <span className="font-medium">{t.ticket_id}</span>
              <span style={{ color: "var(--text-secondary)" }}> · {t.summary}</span>
            </li>
          ))}
        </ul>
      )}
      {tickets.length > 5 && (
        <button onClick={() => setShowAll((v) => !v)} className="ds-link mt-1.5">
          {showAll ? "Show less" : `View all ${tickets.length}`}
        </button>
      )}
    </div>
  );
}
