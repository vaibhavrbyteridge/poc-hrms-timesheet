"use client";

import { DsCard, Skeleton } from "@/components/shell/ui";
import type { TimeUtilizationBySource } from "@/lib/types";
import { DonutChart, type DonutSlice } from "./charts";

export function TimeBySourceCard({
  data,
  isLoading,
  error,
  onRetry,
}: {
  data: TimeUtilizationBySource | null;
  isLoading: boolean;
  error: boolean;
  onRetry: () => void;
}) {
  const slices: DonutSlice[] =
    data?.breakdown.map((b) => ({
      label: b.source_label,
      value: b.hours,
      color: b.color || "var(--accent-500)",
      percentage: b.percentage,
    })) ?? [];

  return (
    <DsCard title="Time by Source">
      {isLoading ? (
        <div className="flex items-center gap-6">
          <Skeleton className="h-44 w-44 rounded-full" />
          <div className="flex-1 space-y-2">
            {[0, 1, 2].map((i) => (
              <Skeleton key={i} className="h-4 w-full" />
            ))}
          </div>
        </div>
      ) : error ? (
        <div className="py-8 text-center">
          <p className="text-sm" style={{ color: "var(--text-secondary)" }}>
            Couldn&apos;t load time breakdown.
          </p>
          <button onClick={onRetry} className="ds-btn-outline mt-3 h-8 text-xs">
            Retry
          </button>
        </div>
      ) : !data || data.total_hours <= 0 || slices.length === 0 ? (
        <div className="py-8 text-center">
          <p className="text-sm" style={{ color: "var(--text-secondary)" }}>
            No time has been logged for this period.
          </p>
          <a href="/timesheets" className="ds-link mt-2 inline-block">
            Log Time
          </a>
        </div>
      ) : (
        <DonutChart
          slices={slices}
          centerLabel={`${data.total_hours.toFixed(1)}h`}
          centerSub="total"
        />
      )}
    </DsCard>
  );
}
