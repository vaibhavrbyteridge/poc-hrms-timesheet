"use client";

import { useCallback } from "react";
import { api } from "@/lib/api";
import type { PaginatedResult, TimesheetEntry } from "@/lib/types";
import { useApiData } from "./useApiData";
import { DsCard, Skeleton } from "@/components/shell/ui";

const DAY_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const TARGET_PER_DAY = 8;
const CHART_H = 120;

function weekRange() {
  const now = new Date();
  const dow = now.getDay();
  const toMon = dow === 0 ? -6 : 1 - dow;
  const mon = new Date(now);
  mon.setDate(now.getDate() + toMon);
  const sun = new Date(mon);
  sun.setDate(mon.getDate() + 6);
  return {
    start: mon.toISOString().split("T")[0],
    end: sun.toISOString().split("T")[0],
    mon,
  };
}

interface WeekData {
  total: number;
  days: { day: string; hours: number }[];
}

/** Real 7-day bar chart from the /timesheets API with a dashed 8h target line. */
export function WeeklySummaryCard() {
  const fetcher = useCallback(async (): Promise<WeekData> => {
    const { start, end, mon } = weekRange();
    const res = await api.get<PaginatedResult<TimesheetEntry>>(
      `/timesheets?start_date=${start}&end_date=${end}&page_size=50`
    );
    const map = new Map<string, number>();
    for (let i = 0; i < 7; i++) {
      const d = new Date(mon);
      d.setDate(mon.getDate() + i);
      map.set(d.toISOString().split("T")[0], 0);
    }
    let total = 0;
    for (const e of res.items) {
      const h = Number(e.hours);
      map.set(e.entry_date, (map.get(e.entry_date) || 0) + h);
      total += h;
    }
    const days = Array.from(map.values()).map((hours, i) => ({ day: DAY_LABELS[i], hours }));
    return { total, days };
  }, []);

  const { data, loading, error, reload } = useApiData(fetcher);
  const maxScale = Math.max(TARGET_PER_DAY, ...(data?.days.map((d) => d.hours) ?? [0]));
  const targetY = CHART_H - (TARGET_PER_DAY / maxScale) * CHART_H;

  return (
    <DsCard title="Weekly Summary">
      {loading ? (
        <div className="space-y-3">
          <Skeleton className="h-7 w-32" />
          <Skeleton className="h-[120px] w-full" />
        </div>
      ) : error ? (
        <p className="text-sm text-[var(--text-secondary)]">
          Unable to load weekly data. <button onClick={reload} className="ds-link">Retry</button>
        </p>
      ) : (
        <div>
          <p className="text-[22px] font-bold tabular-nums text-[var(--text-primary)]">
            {(data?.total ?? 0).toFixed(2)}
            <span className="ml-1 text-sm font-normal text-[var(--text-secondary)]">hours this week</span>
          </p>

          <div className="relative mt-4" style={{ height: CHART_H }}>
            {/* dashed target line */}
            <div
              className="absolute inset-x-0 border-t border-dashed"
              style={{ top: targetY, borderColor: "var(--warning)" }}
              aria-hidden
            >
              <span className="absolute -top-4 right-0 text-[10px]" style={{ color: "var(--warning)" }}>
                8h target
              </span>
            </div>
            <div className="flex h-full items-end gap-2">
              {data?.days.map(({ day, hours }) => {
                const h = maxScale > 0 ? (hours / maxScale) * CHART_H : 0;
                return (
                  <div key={day} className="group flex flex-1 flex-col items-center justify-end h-full">
                    <div className="relative w-full flex justify-center" style={{ height: CHART_H }}>
                      <div
                        className="absolute bottom-0 w-full max-w-[28px] rounded-t transition-all"
                        style={{
                          height: `${Math.max(h, hours > 0 ? 4 : 3)}px`,
                          background: hours > 0 ? "var(--accent-500)" : "#EAECF2",
                        }}
                        title={`${day}: ${hours.toFixed(2)}h`}
                      />
                      {/* tooltip */}
                      <span className="pointer-events-none absolute -top-6 left-1/2 -translate-x-1/2 whitespace-nowrap rounded bg-[var(--navy-900)] px-1.5 py-0.5 text-[10px] text-white opacity-0 group-hover:opacity-100 transition-opacity tabular-nums">
                        {hours.toFixed(2)}h
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
          <div className="mt-2 flex gap-2">
            {DAY_LABELS.map((d) => (
              <span key={d} className="flex-1 text-center text-[11px] text-[var(--text-secondary)]">{d}</span>
            ))}
          </div>
        </div>
      )}
    </DsCard>
  );
}
