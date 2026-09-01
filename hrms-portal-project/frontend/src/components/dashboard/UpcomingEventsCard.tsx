"use client";

import { useCallback } from "react";
import { api } from "@/lib/api";
import type { CalendarEvent } from "@/lib/types";
import { useApiData } from "./useApiData";
import { DsCard, Skeleton } from "@/components/shell/ui";

const MAX_VISIBLE = 5;

interface EventRow {
  key: string;
  name: string;
  start: Date;
  durationMin: number;
  attendees: number;
}

function fmtDateLabel(d: Date): string {
  const today = new Date();
  const tomorrow = new Date();
  tomorrow.setDate(today.getDate() + 1);
  const same = (a: Date, b: Date) => a.toDateString() === b.toDateString();
  if (same(d, today)) return "Today";
  if (same(d, tomorrow)) return "Tomorrow";
  return d.toLocaleDateString([], { weekday: "short", day: "numeric", month: "short" });
}

/** Compact agenda: deduped, max 5 events, grouped by day, duration pills. */
export function UpcomingEventsCard() {
  const fetcher = useCallback(async (): Promise<EventRow[]> => {
    const today = new Date();
    const end = new Date();
    end.setDate(today.getDate() + 7);
    const s = today.toISOString().split("T")[0];
    const e = end.toISOString().split("T")[0];
    const events = await api.get<CalendarEvent[]>(
      `/calendar/events?start_date=${s}&end_date=${e}`
    );

    // Deduplicate: prefer a stable identity. CalendarEvent has no id in the
    // type, so key on name + start_time (safe display-side dedup).
    const seen = new Set<string>();
    const rows: EventRow[] = [];
    for (const ev of events) {
      const key = `${ev.name}|${ev.start_time}`;
      if (seen.has(key)) continue;
      seen.add(key);
      const start = new Date(ev.start_time);
      const endT = ev.end_time ? new Date(ev.end_time) : start;
      const durationMin = Math.max(Math.round((endT.getTime() - start.getTime()) / 60000), 0);
      rows.push({
        key,
        name: ev.name,
        start,
        durationMin,
        attendees: Array.isArray(ev.attendees) ? ev.attendees.length : 0,
      });
    }
    rows.sort((a, b) => a.start.getTime() - b.start.getTime());
    return rows;
  }, []);

  const { data, loading, error, reload } = useApiData(fetcher);
  const total = data?.length ?? 0;
  const visible = (data ?? []).slice(0, MAX_VISIBLE);

  return (
    <DsCard title="Upcoming Events">
      {loading ? (
        <div className="space-y-2">
          <Skeleton className="h-12 w-full" />
          <Skeleton className="h-12 w-full" />
          <Skeleton className="h-12 w-2/3" />
        </div>
      ) : error ? (
        <p className="text-sm text-[var(--text-secondary)]">
          Unable to load events. <button onClick={reload} className="ds-link">Retry</button>
        </p>
      ) : total === 0 ? (
        <p className="py-6 text-center text-sm text-[var(--text-secondary)]">
          No meetings scheduled.
        </p>
      ) : (
        <>
          <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
            {visible.map((ev) => (
              <li key={ev.key} className="flex items-center gap-3 py-3" style={{ minHeight: 56 }}>
                <div className="w-[72px] shrink-0 text-xs text-[var(--text-secondary)]">
                  {fmtDateLabel(ev.start)}
                </div>
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-medium text-[var(--text-primary)] truncate">{ev.name}</p>
                  <p className="text-xs text-[var(--text-secondary)]">
                    {ev.start.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                    {ev.attendees > 0 ? ` · ${ev.attendees} attendee${ev.attendees > 1 ? "s" : ""}` : ""}
                  </p>
                </div>
                {ev.durationMin > 0 && (
                  <span
                    className="shrink-0 rounded-full px-2.5 py-0.5 text-xs font-medium"
                    style={{ background: "var(--accent-50)", color: "var(--accent-500)" }}
                  >
                    {ev.durationMin >= 60
                      ? `${(ev.durationMin / 60).toFixed(ev.durationMin % 60 ? 1 : 0)}h`
                      : `${ev.durationMin}m`}
                  </span>
                )}
              </li>
            ))}
          </ul>
          {total > MAX_VISIBLE && (
            <p className="pt-3 text-center">
              <span className="ds-link">View all {total} events</span>
            </p>
          )}
        </>
      )}
    </DsCard>
  );
}
