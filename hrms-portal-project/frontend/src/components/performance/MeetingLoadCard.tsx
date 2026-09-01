"use client";

import { DsCard, Skeleton } from "@/components/shell/ui";
import { IconClock } from "./icons";

export interface MeetingLoad {
  count: number;
  totalHours: number;
  avgDurationMin: number;
  pctOfLogged: number | null; // null when total logged hours is 0
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg p-3" style={{ background: "#F7F8FC", border: "1px solid var(--border)" }}>
      <div className="text-xl font-semibold tabular-nums" style={{ color: "var(--text-primary)" }}>
        {value}
      </div>
      <div className="text-xs" style={{ color: "var(--text-secondary)" }}>
        {label}
      </div>
    </div>
  );
}

export function MeetingLoadCard({
  data,
  isLoading,
  error,
  onRetry,
}: {
  data: MeetingLoad | null;
  isLoading: boolean;
  error: boolean;
  onRetry: () => void;
}) {
  return (
    <DsCard title="Meeting Load">
      {isLoading ? (
        <div className="grid grid-cols-2 gap-3">
          {[0, 1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-16 w-full" />
          ))}
        </div>
      ) : error ? (
        <div className="py-8 text-center">
          <p className="text-sm" style={{ color: "var(--text-secondary)" }}>
            Couldn&apos;t load meetings.
          </p>
          <button onClick={onRetry} className="ds-btn-outline mt-3 h-8 text-xs">
            Retry
          </button>
        </div>
      ) : !data || data.count === 0 ? (
        <div className="flex flex-col items-center py-8 text-center">
          <IconClock className="mb-2 h-6 w-6" style={{ color: "var(--text-secondary)" }} />
          <p className="text-sm" style={{ color: "var(--text-secondary)" }}>
            No meetings found for this period.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-3">
          <Stat label="Meetings" value={`${data.count}`} />
          <Stat label="Total Hours" value={`${data.totalHours.toFixed(1)}h`} />
          <Stat label="Avg Duration" value={`${Math.round(data.avgDurationMin)} min`} />
          <Stat
            label="% of Logged Time"
            value={data.pctOfLogged === null ? "—" : `${Math.round(data.pctOfLogged)}%`}
          />
        </div>
      )}
    </DsCard>
  );
}
