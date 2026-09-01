"use client";

import { DsCard, StatusPill, Skeleton } from "@/components/shell/ui";
import type { PerformanceDashboard } from "@/lib/types";
function statusForScore(score: number): { tone: "success" | "warning" | "danger"; label: string } {
  if (score >= 80) return { tone: "success", label: "On Track" };
  if (score >= 60) return { tone: "warning", label: "On Track" };
  if (score >= 40) return { tone: "warning", label: "Needs Attention" };
  return { tone: "danger", label: "At Risk" };
}

/**
 * Compact Performance Score card. No fake score-trend chart — real historical
 * scores aren't persisted (POC), so we show the current score prominently with
 * a status badge and a small radial gauge instead.
 */
export function HeroScoreCard({
  dashboard,
  isLoading,
}: {
  dashboard: PerformanceDashboard | null;
  isLoading: boolean;
}) {
  if (isLoading || !dashboard) {
    return (
      <DsCard title="Performance Score">
        <div className="flex items-center gap-6">
          <Skeleton className="h-28 w-28 rounded-full" />
          <div className="space-y-3">
            <Skeleton className="h-6 w-24" />
            <Skeleton className="h-4 w-40" />
          </div>
        </div>
      </DsCard>
    );
  }

  const score = Math.round(dashboard.overall_score);
  const status = statusForScore(score);

  // Radial gauge geometry
  const size = 132;
  const stroke = 12;
  const r = (size - stroke) / 2;
  const cx = size / 2;
  const cy = size / 2;
  const circ = 2 * Math.PI * r;
  const filled = (score / 100) * circ;
  const gaugeColor =
    status.tone === "success" ? "var(--success)" : status.tone === "warning" ? "var(--warning)" : "var(--danger)";

  return (
    <DsCard title="Performance Score">
      <div className="flex items-center gap-6">
        <svg viewBox={`0 0 ${size} ${size}`} width={size} height={size} role="img" aria-label={`Performance score ${score} out of 100`}>
          <circle cx={cx} cy={cy} r={r} fill="none" stroke="var(--border)" strokeWidth={stroke} opacity={0.5} />
          <circle
            cx={cx}
            cy={cy}
            r={r}
            fill="none"
            stroke={gaugeColor}
            strokeWidth={stroke}
            strokeLinecap="round"
            strokeDasharray={`${filled} ${circ - filled}`}
            transform={`rotate(-90 ${cx} ${cy})`}
          />
          <text x={cx} y={cy - 2} textAnchor="middle" fontSize="30" fontWeight="700" fill="var(--text-primary)">
            {score}
          </text>
          <text x={cx} y={cy + 18} textAnchor="middle" fontSize="11" fill="var(--text-secondary)">
            / 100
          </text>
        </svg>

        <div>
          <StatusPill tone={status.tone}>{status.label}</StatusPill>
          <p className="mt-3 text-sm" style={{ color: "var(--text-secondary)" }}>
            A blended score across timesheet, Jira, KPI and consistency.
          </p>
          <p className="mt-1 text-xs" style={{ color: "var(--text-secondary)" }}>
            Calculated by the system — the AI below explains what&apos;s driving it.
          </p>
        </div>
      </div>
    </DsCard>
  );
}
