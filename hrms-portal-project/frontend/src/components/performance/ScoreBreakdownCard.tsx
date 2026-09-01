"use client";

import { DsCard, Skeleton } from "@/components/shell/ui";
import type { ScoreBreakdown } from "@/lib/types";
import { ProgressBar } from "./charts";

interface Row {
  label: string;
  value: number;
  max: number;
  /** true when the component is 0 purely because there is no data to score */
  noData: boolean;
  tip: string;
}

/**
 * Score Breakdown as horizontal progress bars.
 * Manager Rating is intentionally EXCLUDED (always 0, not scored).
 */
export function ScoreBreakdownCard({
  breakdown,
  hasKpis,
  isLoading,
}: {
  breakdown: ScoreBreakdown | null;
  /** whether the user has any KPIs configured (drives the KPI "no data" note) */
  hasKpis: boolean;
  isLoading: boolean;
}) {
  if (isLoading || !breakdown) {
    return (
      <DsCard title="Score Breakdown">
        <div className="space-y-5">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="space-y-2">
              <Skeleton className="h-4 w-40" />
              <Skeleton className="h-2 w-full" />
            </div>
          ))}
        </div>
      </DsCard>
    );
  }

  const rows: Row[] = [
    {
      label: "Timesheet Compliance",
      value: breakdown.timesheet_compliance,
      max: 25,
      noData: false,
      tip: "What moves this score? Logging your expected hours consistently across working days.",
    },
    {
      label: "Jira Completion",
      value: breakdown.jira_completion,
      max: 25,
      noData: false,
      tip: "What moves this score? Completing assigned Jira tasks and story points.",
    },
    {
      label: "KPI Progress",
      value: breakdown.kpi_progress,
      max: 25,
      noData: !hasKpis,
      tip: "What moves this score? Marking your quarterly KPIs complete before the deadline.",
    },
    {
      label: "Work Consistency",
      value: breakdown.work_consistency,
      max: 15,
      noData: false,
      tip: "What moves this score? Steady daily hours with fewer under- or over-utilised days.",
    },
  ];

  return (
    <DsCard title="Score Breakdown">
      <div className="space-y-5">
        {rows.map((r) => (
          <div key={r.label} title={r.tip}>
            <div className="mb-1.5 flex items-center justify-between text-sm">
              <span style={{ color: "var(--text-primary)" }}>{r.label}</span>
              <span className="tabular-nums" style={{ color: "var(--text-secondary)" }}>
                {r.noData ? "—" : `${r.value.toFixed(1)} / ${r.max}`}
              </span>
            </div>
            <ProgressBar value={r.noData ? 0 : r.value} max={r.max} />
            {r.noData && (
              <p className="mt-1 text-xs" style={{ color: "var(--text-secondary)" }}>
                No KPIs configured yet — this won&apos;t count against you.
              </p>
            )}
          </div>
        ))}
      </div>
    </DsCard>
  );
}
