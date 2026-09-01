"use client";

import { DsCard, StatusPill, Skeleton } from "@/components/shell/ui";
import type { NextAction } from "@/lib/types";
import { IconSparkle } from "./icons";

function urgencyTone(u: NextAction["urgency"]): "danger" | "warning" | "info" | "neutral" {
  if (u === "critical") return "danger";
  if (u === "high") return "warning";
  if (u === "medium") return "info";
  return "neutral";
}

function urgencyLabel(u: NextAction["urgency"]): string {
  return { critical: "Critical", high: "High Priority", medium: "Medium", low: "Low" }[u] ?? u;
}

function categoryLabel(c: NextAction["category"]): string {
  return { jira: "Jira", timesheet: "Timesheet", kpi: "KPI", workload: "Workload" }[c] ?? c;
}

/** Map a category to its in-app destination so "View" is actionable. */
function categoryHref(c: NextAction["category"]): string | null {
  return { jira: "/timesheets", timesheet: "/timesheets", kpi: null, workload: null }[c] ?? null;
}

function accentForUrgency(u: NextAction["urgency"]): string {
  if (u === "critical") return "var(--danger)";
  if (u === "high") return "var(--warning)";
  if (u === "medium") return "var(--accent-500)";
  return "var(--border)";
}

export function NextActionsPanel({
  actions,
  isGenerating,
  isGenerated,
  onGenerate,
}: {
  actions: NextAction[];
  isGenerating: boolean;
  isGenerated: boolean;
  onGenerate: () => void;
}) {
  return (
    <DsCard
      title="What Should I Do Next?"
      action={
        <StatusPill tone="info" icon={<IconSparkle className="h-3 w-3" />}>
          AI
        </StatusPill>
      }
    >
      {isGenerating ? (
        <div className="space-y-3">
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-20 w-full" />
          ))}
        </div>
      ) : !isGenerated ? (
        <div className="flex flex-col items-center py-10 text-center">
          <IconSparkle className="mb-2 h-7 w-7" style={{ color: "var(--accent-500)" }} />
          <p className="mb-1 text-sm font-medium" style={{ color: "var(--text-primary)" }}>
            Get your prioritised next actions
          </p>
          <p className="mb-4 max-w-sm text-sm" style={{ color: "var(--text-secondary)" }}>
            The AI reviews your pending Jira tickets, KPI progress, today&apos;s hours and remaining capacity to tell you exactly what to focus on.
          </p>
          <button onClick={onGenerate} className="ds-btn-primary">
            <IconSparkle className="h-4 w-4" />
            Generate AI Feedback
          </button>
        </div>
      ) : actions.length === 0 ? (
        <p className="py-10 text-center text-sm" style={{ color: "var(--text-secondary)" }}>
          You&apos;re all caught up — no priority actions right now. Nice work.
        </p>
      ) : (
        <>
          <p className="mb-3 text-sm" style={{ color: "var(--text-secondary)" }}>
            Based on your current workload, progress and deadlines.
          </p>
          <ol className="space-y-3">
            {actions.slice(0, 5).map((a, i) => {
              const href = categoryHref(a.category);
              return (
                <li
                  key={i}
                  className="flex gap-3 rounded-lg p-3"
                  style={{
                    background: "var(--surface)",
                    border: "1px solid var(--border)",
                    borderLeft: `3px solid ${accentForUrgency(a.urgency)}`,
                  }}
                >
                  <span
                    className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-sm font-bold"
                    style={{ background: "var(--accent-50)", color: "var(--accent-600)" }}
                  >
                    {a.priority}
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="mb-1 flex flex-wrap items-center gap-2">
                      <StatusPill tone={urgencyTone(a.urgency)}>{urgencyLabel(a.urgency)}</StatusPill>
                      <StatusPill tone="neutral">{categoryLabel(a.category)}</StatusPill>
                    </div>
                    <p className="text-sm font-semibold" style={{ color: "var(--text-primary)" }}>
                      {a.title}
                    </p>
                    {a.description && (
                      <p className="mt-0.5 text-xs leading-relaxed" style={{ color: "var(--text-secondary)" }}>
                        {a.description}
                      </p>
                    )}
                    <div className="mt-1.5 flex items-center gap-3">
                      {a.due_info && (
                        <span className="text-xs" style={{ color: "var(--text-secondary)" }}>
                          {a.due_info}
                        </span>
                      )}
                      {href && (
                        <a href={href} className="ds-link text-xs">
                          {a.category === "jira" ? "View Task" : "Open"}
                        </a>
                      )}
                    </div>
                  </div>
                </li>
              );
            })}
          </ol>
        </>
      )}
    </DsCard>
  );
}
