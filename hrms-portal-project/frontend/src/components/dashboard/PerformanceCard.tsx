"use client";

import { useCallback } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import type { PerformanceDashboard } from "@/lib/types";
import { useApiData } from "./useApiData";
import { DsCard, StatusPill, Skeleton } from "@/components/shell/ui";

function ring(score: number) {
  if (score >= 80) return "var(--success)";
  if (score >= 60) return "var(--warning)";
  return "var(--danger)";
}

/** SVG donut score + status + 3 sub-metric tiles + full-dashboard CTA. */
export function PerformanceCard() {
  const fetcher = useCallback(
    () => api.get<PerformanceDashboard>("/performance/dashboard?period=monthly"),
    []
  );
  const { data, loading, error, reload } = useApiData(fetcher);

  const score = data ? Math.round(data.overall_score) : 0;
  const color = ring(score);
  const circumference = 2 * Math.PI * 28; // r=28
  const dash = (score / 100) * circumference;

  const workload = data?.work_utilization?.workload_status;
  const statusTone = score >= 80 ? "success" : score >= 60 ? "warning" : "danger";
  const statusText = score >= 80 ? "On Track" : score >= 60 ? "Good" : "At Risk";

  return (
    <DsCard title="My Performance">
      {loading ? (
        <div className="space-y-4">
          <Skeleton className="h-16 w-full" />
          <Skeleton className="h-16 w-full" />
        </div>
      ) : error ? (
        <p className="text-sm text-[var(--text-secondary)]">
          Performance data is not available yet.{" "}
          <button onClick={reload} className="ds-link">Retry</button>
        </p>
      ) : (
        <div className="space-y-4">
          <div className="flex items-center gap-4">
            {/* 64px donut */}
            <svg width="64" height="64" viewBox="0 0 64 64" className="shrink-0">
              <circle cx="32" cy="32" r="28" fill="none" stroke="#EEF0F5" strokeWidth="7" />
              <circle
                cx="32" cy="32" r="28" fill="none"
                stroke={color} strokeWidth="7" strokeLinecap="round"
                strokeDasharray={`${dash} ${circumference}`}
                transform="rotate(-90 32 32)"
              />
              <text x="32" y="37" textAnchor="middle" className="tabular-nums" fontSize="18" fontWeight="700" fill="var(--text-primary)">
                {score}
              </text>
            </svg>
            <div className="space-y-1">
              <p className="text-xs text-[var(--text-secondary)]">Overall Score</p>
              <StatusPill tone={statusTone as "success" | "warning" | "danger"}>{statusText}</StatusPill>
              {workload === "Underutilised" && (
                <div><StatusPill tone="warning">Underutilised</StatusPill></div>
              )}
            </div>
          </div>

          {/* 3 sub-metric tiles */}
          <div className="grid grid-cols-3 gap-3">
            <MetricTile
              value={`${(data?.work_utilization?.total_hours_logged ?? 0).toFixed(0)}h`}
              label="Hours"
            />
            <MetricTile
              value={`${Math.round(data?.combined_progress?.jira?.completion_rate ?? 0)}%`}
              label="Jira"
            />
            <MetricTile
              value={`${Math.round(data?.combined_progress?.kpi?.progress_percentage ?? 0)}%`}
              label="KPI"
            />
          </div>

          {/* CTA row */}
          <Link
            href="/performance"
            className="flex items-center justify-between rounded-lg px-4 py-3 border transition-colors"
            style={{ background: "var(--accent-50)", borderColor: "var(--border)" }}
          >
            <span className="flex items-center gap-2 text-sm font-medium text-[var(--text-primary)]">
              <svg viewBox="0 0 24 24" fill="none" stroke="var(--accent-500)" strokeWidth="1.8" className="h-4 w-4">
                <path d="M4 19V5M4 19h16M8 15l3-4 3 2 4-6" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              View Full Performance Dashboard
            </span>
            <span style={{ color: "var(--accent-500)" }}>→</span>
          </Link>
        </div>
      )}
    </DsCard>
  );
}

function MetricTile({ value, label }: { value: string; label: string }) {
  return (
    <div
      className="rounded-lg border py-3 text-center"
      style={{ background: "var(--page-bg)", borderColor: "var(--border)" }}
    >
      <p className="text-lg font-bold tabular-nums text-[var(--text-primary)]">{value}</p>
      <p className="text-[11px] text-[var(--text-secondary)]">{label}</p>
    </div>
  );
}
