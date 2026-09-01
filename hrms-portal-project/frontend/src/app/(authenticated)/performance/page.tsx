"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { KPIManagement } from "@/components/kpi";
import type {
  PerformanceDashboard,
  AIFeedback,
  NextAction,
  GenerateAIFeedbackResponse,
  TimeUtilizationBySource,
  PaginatedResult,
  TimesheetEntry,
  KPIQuarterWithProgress,
  JiraTicket,
  CalendarEvent,
} from "@/lib/types";

import { PerformanceHeader } from "@/components/performance/PerformanceHeader";
import { HeroScoreCard } from "@/components/performance/HeroScoreCard";
import { ScoreBreakdownCard } from "@/components/performance/ScoreBreakdownCard";
import { WorkSummaryRow } from "@/components/performance/WorkSummaryRow";
import { DailyHoursCard } from "@/components/performance/DailyHoursCard";
import { WorkProgressCard } from "@/components/performance/WorkProgressCard";
import { TimeBySourceCard } from "@/components/performance/TimeBySourceCard";
import { type MeetingLoad } from "@/components/performance/MeetingLoadCard";
import { NextActionsPanel } from "@/components/performance/NextActionsPanel";
import { AIFeedbackPanel } from "@/components/performance/AIFeedbackPanel";
import { ChatDock } from "@/components/performance/ChatDock";
import { AlertBanner } from "@/components/shell/ui";
import { getPeriodRange, enumerateDays, dayLabel, dayNumber, type PeriodFilter } from "@/components/performance/period";
import type { DailyBar } from "@/components/performance/charts";

const EMPTY_AI_FEEDBACK: AIFeedback = {
  summary: "",
  ai_priority: null,
  strengths: [],
  areas_for_attention: [],
  upcoming_risks: [],
  recommended_actions: [],
};

/** Small independent-fetch hook: keeps one failing card from blanking the page. */
function useCardData<T>(fetcher: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(false);

  const run = useCallback(() => {
    let active = true;
    setIsLoading(true);
    setError(false);
    fetcher()
      .then((res) => {
        if (active) setData(res);
      })
      .catch(() => {
        if (active) setError(true);
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  useEffect(() => {
    const cleanup = run();
    return cleanup;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [run]);

  return { data, isLoading, error, reload: run };
}

export default function PerformancePage() {
  const { user } = useAuth();
  const isManager = user?.role === "admin" || user?.role === "manager";

  const [period, setPeriod] = useState<PeriodFilter>("monthly");
  const [managingKPIs, setManagingKPIs] = useState(false);

  // AI feedback state — starts empty, filled only on demand, reset on period change.
  // Persisted per-period in sessionStorage so it survives tab switches / remounts.
  const [aiFeedback, setAiFeedback] = useState<AIFeedback>(EMPTY_AI_FEEDBACK);
  const [nextActions, setNextActions] = useState<NextAction[]>([]);
  const [isAIGenerated, setIsAIGenerated] = useState(false);
  const [isGeneratingAI, setIsGeneratingAI] = useState(false);
  const [aiError, setAiError] = useState<string | null>(null);

  const range = useMemo(() => getPeriodRange(period), [period]);

  // ---- Independent per-card fetchers -------------------------------------
  const dashboard = useCardData<PerformanceDashboard>(
    () => api.get<PerformanceDashboard>(`/performance/dashboard?period=${period}`),
    [period]
  );

  const timesheets = useCardData<PaginatedResult<TimesheetEntry>>(
    () =>
      api.get<PaginatedResult<TimesheetEntry>>(
        `/timesheets?start_date=${range.start}&end_date=${range.end}&page_size=50`
      ),
    [range.start, range.end]
  );

  const timeBySource = useCardData<TimeUtilizationBySource>(
    () => api.get<TimeUtilizationBySource>(`/performance/time-utilization-by-source?period=${period}`),
    [period]
  );

  const kpiProgress = useCardData<KPIQuarterWithProgress | null>(
    () => api.get<KPIQuarterWithProgress | null>(`/kpis/my-progress`),
    []
  );

  const jiraTickets = useCardData<JiraTicket[]>(() => api.get<JiraTicket[]>(`/jira/tickets`), []);

  const calendar = useCardData<CalendarEvent[]>(
    () => api.get<CalendarEvent[]>(`/calendar/events?start_date=${range.start}&end_date=${range.end}`),
    [range.start, range.end]
  );

  // ---- AI feedback persistence (per-period, session-scoped) --------------
  // Load the cached feedback for the current period on mount / period change.
  // This keeps generated feedback visible across tab switches and remounts,
  // while remaining correctly scoped to the selected period.
  useEffect(() => {
    setAiError(null);
    let cached: {
      ai_feedback: AIFeedback;
      next_actions: NextAction[];
    } | null = null;
    try {
      const raw = sessionStorage.getItem(`perf_ai_feedback_${period}`);
      if (raw) cached = JSON.parse(raw);
    } catch {
      cached = null;
    }
    if (cached) {
      setAiFeedback(cached.ai_feedback);
      setNextActions(cached.next_actions);
      setIsAIGenerated(true);
    } else {
      setAiFeedback(EMPTY_AI_FEEDBACK);
      setNextActions([]);
      setIsAIGenerated(false);
    }
  }, [period]);

  const generateAIFeedback = useCallback(async () => {
    setIsGeneratingAI(true);
    setAiError(null);
    try {
      const result = await api.post<GenerateAIFeedbackResponse>(`/performance/generate-ai-feedback`, {
        period,
      });
      setAiFeedback(result.ai_feedback);
      setNextActions(result.next_actions);
      setIsAIGenerated(true);
      try {
        sessionStorage.setItem(
          `perf_ai_feedback_${period}`,
          JSON.stringify({ ai_feedback: result.ai_feedback, next_actions: result.next_actions })
        );
      } catch {
        /* sessionStorage unavailable — feedback still shows for this session in state */
      }
    } catch {
      setAiError("Couldn't generate AI feedback. Please try again.");
    } finally {
      setIsGeneratingAI(false);
    }
  }, [period]);

  // ---- Derive per-day hours from timesheets ------------------------------
  const dailyBars: DailyBar[] = useMemo(() => {
    const days = enumerateDays(range.start, range.end);
    const byDay: Record<string, number> = {};
    for (const entry of timesheets.data?.items ?? []) {
      byDay[entry.entry_date] = (byDay[entry.entry_date] ?? 0) + Number(entry.hours);
    }
    const dense = days.length > 10;
    return days.map((d) => ({
      label: dense ? dayNumber(d) : dayLabel(d),
      hours: byDay[d] ?? 0,
    }));
  }, [timesheets.data, range.start, range.end]);

  const hasLoggedHours = (timesheets.data?.items?.length ?? 0) > 0;

  // ---- Derive meeting load from calendar events --------------------------
  const meetingLoad: MeetingLoad | null = useMemo(() => {
    if (!calendar.data) return null;
    // Dedup on name + start_time
    const seen = new Set<string>();
    const unique = calendar.data.filter((e) => {
      const key = `${e.name}__${e.start_time}`;
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
    if (unique.length === 0) {
      return { count: 0, totalHours: 0, avgDurationMin: 0, pctOfLogged: null };
    }
    let totalMs = 0;
    for (const e of unique) {
      const start = new Date(e.start_time).getTime();
      const end = new Date(e.end_time).getTime();
      if (!isNaN(start) && !isNaN(end) && end > start) totalMs += end - start;
    }
    const totalHours = totalMs / (1000 * 60 * 60);
    const avgDurationMin = unique.length > 0 ? totalMs / (1000 * 60) / unique.length : 0;
    const logged = dashboard.data?.work_utilization.total_hours_logged ?? 0;
    const pctOfLogged = logged > 0 ? (totalHours / logged) * 100 : null;
    return { count: unique.length, totalHours, avgDurationMin, pctOfLogged };
  }, [calendar.data, dashboard.data]);

  const hasKpis = (kpiProgress.data?.total_kpis ?? 0) > 0;

  const refreshAll = useCallback(() => {
    dashboard.reload();
    timesheets.reload();
    timeBySource.reload();
    kpiProgress.reload();
    jiraTickets.reload();
    calendar.reload();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dashboard, timesheets, timeBySource, kpiProgress, jiraTickets, calendar]);

  return (
    <div className="space-y-6">
      <PerformanceHeader
        period={period}
        onPeriodChange={setPeriod}
        isManager={isManager}
        onManageKPIs={() => setManagingKPIs((v) => !v)}
        managingKPIs={managingKPIs}
        onOverview={() => setManagingKPIs(false)}
        onRefresh={refreshAll}
        onRegenerateAI={generateAIFeedback}
      />

      {aiError && (
        <AlertBanner tone="danger" message={aiError} actionLabel="Retry" onAction={generateAIFeedback} onDismiss={() => setAiError(null)} />
      )}

      {managingKPIs && isManager ? (
        <KPIManagement />
      ) : (
        <>
          {/* ROW 1 — PERFORMANCE SUMMARY: score + breakdown (FACT) */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <HeroScoreCard dashboard={dashboard.data} isLoading={dashboard.isLoading} />
            <ScoreBreakdownCard
              breakdown={dashboard.data?.score_breakdown ?? null}
              hasKpis={hasKpis}
              isLoading={dashboard.isLoading}
            />
          </div>

          {/* ROW 2 — COMPACT WORK SUMMARY (FACT) */}
          <WorkSummaryRow
            utilization={dashboard.data?.work_utilization ?? null}
            meetings={meetingLoad}
            isLoading={dashboard.isLoading || calendar.isLoading}
          />

          {/* ROW 3 — THE TWO CHARTS (FACT): Daily Hours + Time by Source */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <DailyHoursCard
              bars={hasLoggedHours ? dailyBars : []}
              isLoading={timesheets.isLoading || dashboard.isLoading}
              error={timesheets.error}
              onRetry={timesheets.reload}
            />
            <TimeBySourceCard
              data={timeBySource.data}
              isLoading={timeBySource.isLoading}
              error={timeBySource.error}
              onRetry={timeBySource.reload}
            />
          </div>

          {/* ROW 4 — WORK PROGRESS (FACT), compact */}
          <WorkProgressCard
            combined={dashboard.data?.combined_progress ?? null}
            tickets={jiraTickets.data ?? []}
            ticketsLoading={jiraTickets.isLoading}
            kpiData={kpiProgress.data ?? null}
            kpiLoading={kpiProgress.isLoading}
            isManager={isManager}
            onManageKPIs={() => setManagingKPIs(true)}
            dashboardLoading={dashboard.isLoading}
          />

          {/* ROW 5 — WHAT SHOULD I DO NEXT? (AI, primary) */}
          <NextActionsPanel
            actions={nextActions}
            isGenerating={isGeneratingAI}
            isGenerated={isAIGenerated}
            onGenerate={generateAIFeedback}
          />

          {/* ROW 6 — AI PERFORMANCE FEEDBACK (AI, primary) */}
          <AIFeedbackPanel
            data={aiFeedback}
            isGenerating={isGeneratingAI}
            isGenerated={isAIGenerated}
            onRegenerate={generateAIFeedback}
          />
        </>
      )}

      {/* Floating AI chat */}
      <ChatDock />
    </div>
  );
}
