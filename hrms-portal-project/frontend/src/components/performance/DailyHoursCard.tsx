"use client";

import { DsCard, Skeleton } from "@/components/shell/ui";
import { DailyHoursChart, type DailyBar } from "./charts";

/**
 * Chart 1 of 2: Daily Hours vs 8h Target. Chart-only — the utilisation stats
 * live in the compact Work Summary row above, so this card stays tight.
 */
export function DailyHoursCard({
  bars,
  isLoading,
  error,
  onRetry,
}: {
  bars: DailyBar[];
  isLoading: boolean;
  error: boolean;
  onRetry: () => void;
}) {
  return (
    <DsCard title="Daily Hours vs 8h Target">
      {isLoading ? (
        <Skeleton className="h-52 w-full" />
      ) : error ? (
        <div className="py-10 text-center">
          <p className="text-sm" style={{ color: "var(--text-secondary)" }}>
            Couldn&apos;t load daily hours.
          </p>
          <button onClick={onRetry} className="ds-btn-outline mt-3 h-8 text-xs">
            Retry
          </button>
        </div>
      ) : bars.length === 0 ? (
        <div className="py-10 text-center">
          <p className="text-sm" style={{ color: "var(--text-secondary)" }}>
            No time has been logged for this period.
          </p>
          <a href="/timesheets" className="ds-link mt-2 inline-block">
            Log Time
          </a>
        </div>
      ) : (
        <DailyHoursChart bars={bars} target={8} />
      )}
    </DsCard>
  );
}
