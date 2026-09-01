"use client";

import { DsCard, StatusPill, Skeleton } from "@/components/shell/ui";
import type { WorkUtilization } from "@/lib/types";
import type { MeetingLoad } from "./MeetingLoadCard";

function Tile({
  label,
  value,
  tone,
}: {
  label: string;
  value: string;
  tone?: "warning" | "danger";
}) {
  const color =
    tone === "danger" ? "var(--danger)" : tone === "warning" ? "var(--warning)" : "var(--text-primary)";
  return (
    <div className="rounded-lg px-3 py-2.5" style={{ background: "#F7F8FC", border: "1px solid var(--border)" }}>
      <div className="text-lg font-semibold tabular-nums leading-tight" style={{ color }}>
        {value}
      </div>
      <div className="text-xs leading-tight" style={{ color: "var(--text-secondary)" }}>
        {label}
      </div>
    </div>
  );
}

function workloadTone(status?: string): "success" | "warning" | "danger" | "neutral" {
  if (status === "Healthy") return "success";
  if (status === "Underutilised") return "warning";
  if (status === "Overloaded") return "danger";
  return "neutral";
}

/**
 * Compact one-card work summary: six utilisation tiles + a secondary meeting
 * strip. Meeting info is deliberately small (secondary), per spec.
 */
export function WorkSummaryRow({
  utilization,
  meetings,
  isLoading,
}: {
  utilization: WorkUtilization | null;
  meetings: MeetingLoad | null;
  isLoading: boolean;
}) {
  const workloadPill = utilization ? (
    <StatusPill tone={workloadTone(utilization.workload_status)}>{utilization.workload_status}</StatusPill>
  ) : null;

  return (
    <DsCard title="Work Summary" action={workloadPill ?? undefined}>
      {isLoading ? (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-14 w-full" />
          ))}
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            <Tile label="Total Logged" value={`${(utilization?.total_hours_logged ?? 0).toFixed(1)}h`} />
            <Tile label="Expected" value={`${(utilization?.expected_hours ?? 0).toFixed(0)}h`} />
            <Tile label="Avg / Day" value={`${(utilization?.average_hours_per_day ?? 0).toFixed(1)}h`} />
            <Tile label="Days Worked" value={`${utilization?.days_worked ?? 0}`} />
            <Tile
              label="Underutilised"
              value={`${utilization?.underutilized_days ?? 0}`}
              tone={(utilization?.underutilized_days ?? 0) > 0 ? "warning" : undefined}
            />
            <Tile
              label="Overworked"
              value={`${utilization?.overworked_days ?? 0}`}
              tone={(utilization?.overworked_days ?? 0) > 0 ? "danger" : undefined}
            />
          </div>

          {/* Secondary, compact meeting strip */}
          <div
            className="mt-3 flex flex-wrap items-center gap-x-6 gap-y-1 rounded-lg px-3 py-2 text-sm"
            style={{ background: "var(--accent-50)", color: "var(--text-secondary)" }}
          >
            <span className="font-medium" style={{ color: "var(--text-primary)" }}>
              Meetings
            </span>
            <span>
              <span className="tabular-nums font-semibold" style={{ color: "var(--text-primary)" }}>
                {meetings?.count ?? 0}
              </span>{" "}
              scheduled
            </span>
            <span>
              <span className="tabular-nums font-semibold" style={{ color: "var(--text-primary)" }}>
                {(meetings?.totalHours ?? 0).toFixed(1)}h
              </span>{" "}
              meeting time
            </span>
            <span>
              <span className="tabular-nums font-semibold" style={{ color: "var(--text-primary)" }}>
                {meetings?.pctOfLogged == null ? "—" : `${Math.round(meetings.pctOfLogged)}%`}
              </span>{" "}
              of logged time
            </span>
          </div>
        </>
      )}
    </DsCard>
  );
}
