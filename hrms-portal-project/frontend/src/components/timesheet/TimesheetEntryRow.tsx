"use client";

import type { TimesheetEntry } from "@/lib/types";
import { StatusPill } from "@/components/shell/ui";

/** Map an entry status to a StatusPill tone. */
export function statusTone(status: string): "neutral" | "info" | "success" {
  switch ((status || "").toLowerCase()) {
    case "approved":
      return "success";
    case "submitted":
      return "info";
    default:
      return "neutral";
  }
}

/** Human-friendly source label (backend sources: jira, kpi_kra, user_input, teams_call, calendar). */
function sourceLabel(source: string): string {
  switch ((source || "").toLowerCase()) {
    case "jira":
      return "Jira";
    case "kpi_kra":
      return "KPI";
    case "teams_call":
      return "Teams";
    case "calendar":
      return "Calendar";
    case "user_input":
    case "web":
      return "Manual";
    case "ai_suggested":
    case "ai_agent":
      return "AI";
    default:
      return source || "—";
  }
}

const PencilIcon = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="h-4 w-4">
    <path d="M12 20h9M16.5 3.5a2.1 2.1 0 013 3L7 19l-4 1 1-4 12.5-12.5z" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);
const TrashIcon = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="h-4 w-4">
    <path d="M3 6h18M8 6V4a1 1 0 011-1h6a1 1 0 011 1v2m2 0v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6h14z" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);
const LockIcon = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="h-4 w-4">
    <rect x="4" y="11" width="16" height="9" rx="2" />
    <path d="M8 11V8a4 4 0 018 0v3" strokeLinecap="round" />
  </svg>
);

/**
 * Shared, compact timesheet entry row used by both DayEntriesPanel and
 * DailyEntryView so the two views stay visually consistent.
 */
export function TimesheetEntryRow({
  entry,
  onEdit,
  onDelete,
  deleting = false,
}: {
  entry: TimesheetEntry;
  onEdit?: (entry: TimesheetEntry) => void;
  onDelete?: (entry: TimesheetEntry) => void;
  deleting?: boolean;
}) {
  const approved = entry.status === "approved";

  return (
    <div className="group flex items-start gap-3 py-3">
      <div className="min-w-0 flex-1">
        {/* Line 1: jira chip + status */}
        <div className="flex items-center gap-2 flex-wrap">
          {entry.jira_ref && (
            <span
              className="font-mono text-xs font-medium rounded px-1.5 py-0.5"
              style={{ background: "var(--page-bg)", color: "var(--text-primary)", border: "1px solid var(--border)" }}
            >
              {entry.jira_ref}
            </span>
          )}
          <StatusPill tone={statusTone(entry.status)}>{entry.status}</StatusPill>
        </div>
        {/* Line 2: description (max 2 lines) */}
        <p
          className="mt-1 text-sm text-[var(--text-secondary)]"
          style={{ display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical", overflow: "hidden" }}
          title={entry.description}
        >
          {entry.description}
        </p>
      </div>

      {/* Right: hours + source + actions */}
      <div className="flex shrink-0 items-center gap-3">
        <div className="text-right">
          <div className="text-sm font-bold tabular-nums text-[var(--text-primary)]">
            {Number(entry.hours).toFixed(2)}h
          </div>
          <div className="text-[11px] text-[var(--text-secondary)]">{sourceLabel(entry.source)}</div>
        </div>

        {approved ? (
          <span
            className="p-1.5 text-[var(--text-secondary)]"
            title="Approved entries can't be edited"
            aria-label="Approved entries can't be edited"
          >
            {LockIcon}
          </span>
        ) : (
          <div className="flex items-center gap-0.5 opacity-100 sm:opacity-0 sm:group-hover:opacity-100 transition-opacity">
            {onEdit && (
              <button
                onClick={() => onEdit(entry)}
                className="p-1.5 rounded text-[var(--text-secondary)] hover:text-[var(--accent-500)] hover:bg-[var(--accent-50)] transition-colors"
                aria-label={`Edit ${entry.jira_ref || "entry"}`}
                title="Edit"
              >
                {PencilIcon}
              </button>
            )}
            {onDelete && (
              <button
                onClick={() => onDelete(entry)}
                disabled={deleting}
                className="p-1.5 rounded text-[var(--text-secondary)] hover:text-[var(--danger)] hover:bg-red-50 transition-colors disabled:opacity-50"
                aria-label={`Delete ${entry.jira_ref || "entry"}`}
                title="Delete"
              >
                {TrashIcon}
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
