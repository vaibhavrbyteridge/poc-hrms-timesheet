"use client";

import { useCallback } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import type {
  CalendarEvent,
  JiraTicket,
  PaginatedResult,
  PerformanceDashboard,
  TimesheetEntry,
} from "@/lib/types";
import { useApiData } from "./useApiData";
import { StatusPill, Skeleton } from "@/components/shell/ui";

const WEEK_TARGET = 40;

function weekRange() {
  const now = new Date();
  const dow = now.getDay();
  const toMon = dow === 0 ? -6 : 1 - dow;
  const mon = new Date(now);
  mon.setDate(now.getDate() + toMon);
  const sun = new Date(mon);
  sun.setDate(mon.getDate() + 6);
  return { start: mon.toISOString().split("T")[0], end: sun.toISOString().split("T")[0] };
}

function todayStr() {
  return new Date().toISOString().split("T")[0];
}

/* --- card shell --- */
function StatCard({ children }: { children: React.ReactNode }) {
  return (
    <div className="ds-card px-5 py-4 min-h-[96px] flex flex-col justify-center">
      {children}
    </div>
  );
}

function Label({ children }: { children: React.ReactNode }) {
  return (
    <p className="text-[11px] font-medium uppercase tracking-wide text-[var(--text-secondary)]">
      {children}
    </p>
  );
}

/* --- Card 1: Hours this week --- */
function HoursCard() {
  const fetcher = useCallback(async () => {
    const { start, end } = weekRange();
    const res = await api.get<PaginatedResult<TimesheetEntry>>(
      `/timesheets?start_date=${start}&end_date=${end}&page_size=50`
    );
    const total = res.items.reduce((s, e) => s + Number(e.hours), 0);
    return total;
  }, []);
  const { data, loading, error } = useApiData(fetcher);
  const hours = data ?? 0;
  const pct = Math.min((hours / WEEK_TARGET) * 100, 100);

  return (
    <StatCard>
      <Label>Hours this week</Label>
      {loading ? (
        <Skeleton className="h-7 w-20 mt-1" />
      ) : (
        <>
          <p className="text-[28px] font-bold leading-tight tabular-nums text-[var(--text-primary)]">
            {error ? "—" : hours.toFixed(2)}
          </p>
          <p className="text-xs text-[var(--text-secondary)]">of {WEEK_TARGET}h target</p>
          <div className="mt-2 h-1.5 w-full rounded-full bg-[#EEF0F5] overflow-hidden">
            <div className="h-full rounded-full" style={{ width: `${pct}%`, background: "var(--accent-500)" }} />
          </div>
        </>
      )}
    </StatCard>
  );
}

/* --- Card 2: Performance score --- */
function ScoreCard() {
  const fetcher = useCallback(
    () => api.get<PerformanceDashboard>("/performance/dashboard?period=monthly"),
    []
  );
  const { data, loading, error } = useApiData(fetcher);
  const score = data ? Math.round(data.overall_score) : 0;
  const tone = score >= 80 ? "success" : score >= 60 ? "info" : "danger";
  const label = score >= 80 ? "On Track" : score >= 60 ? "Good" : "At Risk";

  return (
    <StatCard>
      <Label>Performance score</Label>
      {loading ? (
        <Skeleton className="h-7 w-16 mt-1" />
      ) : error ? (
        <p className="text-sm text-[var(--text-secondary)] mt-1">Unavailable</p>
      ) : (
        <>
          <p className="text-[28px] font-bold leading-tight tabular-nums text-[var(--text-primary)]">
            {score}
          </p>
          <div className="mt-1">
            <StatusPill tone={tone as "success" | "info" | "danger"}>{label}</StatusPill>
          </div>
        </>
      )}
    </StatCard>
  );
}

/* --- Card 3: Jira completion --- */
function JiraCard() {
  const fetcher = useCallback(async () => {
    const [perf, tickets] = await Promise.all([
      api.get<PerformanceDashboard>("/performance/dashboard?period=monthly").catch(() => null),
      api.get<JiraTicket[]>("/jira/tickets").catch(() => [] as JiraTicket[]),
    ]);
    const rate = perf?.combined_progress?.jira?.completion_rate ?? 0;
    const open = tickets.filter((t) => (t.status || "").toLowerCase() !== "done").length;
    return { rate, open };
  }, []);
  const { data, loading } = useApiData(fetcher);

  return (
    <StatCard>
      <Label>Jira completion</Label>
      {loading ? (
        <Skeleton className="h-7 w-16 mt-1" />
      ) : (
        <>
          <p className="text-[28px] font-bold leading-tight tabular-nums text-[var(--text-primary)]">
            {Math.round(data?.rate ?? 0)}%
          </p>
          <div className="flex items-center justify-between">
            <p className="text-xs text-[var(--text-secondary)]">{data?.open ?? 0} open tasks</p>
            <Link href="/connections" className="ds-link text-xs">Jira →</Link>
          </div>
        </>
      )}
    </StatCard>
  );
}

/* --- Card 4: Meetings today --- */
function MeetingsCard() {
  const fetcher = useCallback(async () => {
    const today = todayStr();
    const events = await api.get<CalendarEvent[]>(
      `/calendar/events?start_date=${today}&end_date=${today}`
    );
    // Dedup by name+start (backend may return repeats).
    const seen = new Set<string>();
    const unique = events.filter((e) => {
      const k = `${e.name}|${e.start_time}`;
      if (seen.has(k)) return false;
      seen.add(k);
      return true;
    });
    unique.sort((a, b) => a.start_time.localeCompare(b.start_time));
    const next = unique[0];
    const nextTime = next
      ? new Date(next.start_time).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
      : null;
    return { count: unique.length, nextTime };
  }, []);
  const { data, loading } = useApiData(fetcher);

  return (
    <StatCard>
      <Label>Meetings today</Label>
      {loading ? (
        <Skeleton className="h-7 w-12 mt-1" />
      ) : (
        <>
          <p className="text-[28px] font-bold leading-tight tabular-nums text-[var(--text-primary)]">
            {data?.count ?? 0}
          </p>
          <p className="text-xs text-[var(--text-secondary)]">
            {data?.nextTime ? `Next at ${data.nextTime}` : "No meetings scheduled"}
          </p>
        </>
      )}
    </StatCard>
  );
}

export function KpiStrip() {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
      <HoursCard />
      <ScoreCard />
      <JiraCard />
      <MeetingsCard />
    </div>
  );
}
