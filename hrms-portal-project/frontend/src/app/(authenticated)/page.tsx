"use client";

import { useCallback, useState } from "react";
import { api } from "@/lib/api";
import type { PerformanceDashboard } from "@/lib/types";
import { useApiData } from "@/components/dashboard/useApiData";
import { AlertBanner } from "@/components/shell/ui";
import { KpiStrip } from "@/components/dashboard/KpiStrip";
import { Microsoft365Card } from "@/components/dashboard/Microsoft365Card";
import { TodayEntriesCard } from "@/components/dashboard/TodayEntriesCard";
import { WeeklySummaryCard } from "@/components/dashboard/WeeklySummaryCard";
import { PerformanceCard } from "@/components/dashboard/PerformanceCard";
import { UpcomingEventsCard } from "@/components/dashboard/UpcomingEventsCard";
import { JiraTasksTable } from "@/components/dashboard/JiraTasksTable";

/**
 * ADP-inspired HRMS dashboard.
 *
 * Hierarchy: title → alert banner → KPI strip → Microsoft 365 card →
 * 60/40 content columns → full-width Jira tasks table. All cards load
 * independently from real backend APIs.
 */
export default function DashboardPage() {
  const [dismissed, setDismissed] = useState(false);

  const perfFetcher = useCallback(
    () => api.get<PerformanceDashboard>("/performance/dashboard?period=monthly"),
    []
  );
  const { data: perf } = useApiData(perfFetcher);

  const score = perf ? Math.round(perf.overall_score) : null;
  const actions = perf?.next_actions?.length ?? 0;
  const showAlert =
    !dismissed && score !== null && (score < 60 || actions > 0);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-[24px] font-bold text-[var(--text-primary)]">Timesheet Overview</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Track your work, meetings, utilisation and performance.
        </p>
      </div>

      {/* Alert banner (shown once, not duplicated inside cards) */}
      {showAlert && (
        <AlertBanner
          tone={score !== null && score < 60 ? "danger" : "warning"}
          message={
            score !== null && score < 60
              ? `Your performance is At Risk — ${actions} action${actions !== 1 ? "s" : ""} recommended`
              : `You have ${actions} recommended action${actions !== 1 ? "s" : ""}`
          }
          actionLabel="Review actions"
          onAction={() => {
            window.location.href = "/performance";
          }}
          onDismiss={() => setDismissed(true)}
        />
      )}

      {/* KPI strip */}
      <KpiStrip />

      {/* Microsoft 365 connection */}
      <Microsoft365Card />

      {/* 60/40 content columns */}
      <div className="grid grid-cols-1 lg:grid-cols-[3fr_2fr] gap-4">
        <div className="space-y-4">
          <TodayEntriesCard />
          <PerformanceCard />
        </div>
        <div className="space-y-4">
          <WeeklySummaryCard />
          <UpcomingEventsCard />
        </div>
      </div>

      {/* Full-width Jira tasks */}
      <JiraTasksTable />
    </div>
  );
}
