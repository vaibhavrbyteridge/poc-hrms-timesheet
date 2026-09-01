"use client";

import { useState } from "react";
import type { TimesheetEntry, TimesheetCreate, TimesheetUpdate } from "@/lib/types";
import { TimesheetForm } from "./TimesheetForm";
import { TimesheetEntryRow } from "./TimesheetEntryRow";
import { Skeleton } from "@/components/shell/ui";

interface DailyEntryViewProps {
  entries: TimesheetEntry[];
  totalHours: number;
  onAddEntry: (data: TimesheetCreate) => Promise<void>;
  onUpdateEntry: (entryId: string, data: TimesheetUpdate) => Promise<void>;
  onDeleteEntry: (entryId: string) => Promise<void>;
  onSubmitTimesheet: () => Promise<void>;
  isLoading?: boolean;
  isSaving?: boolean;
  addFormOpen?: boolean;
  onAddFormOpenChange?: (open: boolean) => void;
}

const TARGET = 8;

function formatToday(): string {
  return new Date().toLocaleDateString("en-US", {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
  });
}
function getTodayDateString(): string {
  return new Date().toISOString().split("T")[0];
}

const PlusIcon = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="h-4 w-4">
    <path d="M12 5v14M5 12h14" strokeLinecap="round" />
  </svg>
);
const ClockIcon = (
  <svg viewBox="0 0 48 48" fill="none" stroke="currentColor" strokeWidth="1.5" className="h-12 w-12">
    <circle cx="24" cy="24" r="18" />
    <path d="M24 14v10l7 4" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

/**
 * Daily view — same design language as the calendar day panel, reusing the
 * shared TimesheetEntryRow so both views stay consistent.
 */
export function DailyEntryView({
  entries,
  totalHours,
  onAddEntry,
  onUpdateEntry,
  onDeleteEntry,
  onSubmitTimesheet,
  isLoading = false,
  isSaving = false,
  addFormOpen,
  onAddFormOpenChange,
}: DailyEntryViewProps) {
  const [internalAdd, setInternalAdd] = useState(false);
  const showAddForm = addFormOpen ?? internalAdd;
  const setShowAddForm = (v: boolean) => {
    setInternalAdd(v);
    onAddFormOpenChange?.(v);
  };
  const [editingEntryId, setEditingEntryId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const todayStr = getTodayDateString();
  const hasDrafts = entries.some((e) => e.status === "draft");
  const allApproved = entries.length > 0 && entries.every((e) => e.status === "approved");
  const pct = Math.min((totalHours / TARGET) * 100, 100);
  const progressColor = totalHours >= TARGET ? "var(--success)" : "var(--accent-500)";

  const editingEntry = editingEntryId ? entries.find((e) => e.id === editingEntryId) : undefined;

  async function handleAdd(data: TimesheetCreate | TimesheetUpdate) {
    const d = data as TimesheetCreate;
    d.entry_date = todayStr;
    await onAddEntry(d);
    setShowAddForm(false);
  }
  async function handleUpdate(data: TimesheetCreate | TimesheetUpdate) {
    if (!editingEntryId) return;
    await onUpdateEntry(editingEntryId, data as TimesheetUpdate);
    setEditingEntryId(null);
  }
  async function handleDelete(entry: TimesheetEntry) {
    setDeletingId(entry.id);
    try {
      await onDeleteEntry(entry.id);
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <div>
      {/* Header + progress */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-base font-semibold text-[var(--text-primary)]">{formatToday()}</h2>
          <p className="text-sm text-[var(--text-secondary)]">
            {entries.length} {entries.length === 1 ? "entry" : "entries"} · {totalHours}h total
          </p>
        </div>
        {!showAddForm && !editingEntryId && (
          <button onClick={() => setShowAddForm(true)} className="ds-btn-primary">
            {PlusIcon} Add time entry
          </button>
        )}
      </div>

      <div className="mt-3">
        <div className="h-1 w-full rounded-full" style={{ background: "#EEF0F5" }}>
          <div className="h-full rounded-full transition-all" style={{ width: `${pct}%`, background: progressColor }} />
        </div>
        <p className="mt-1 text-[11px] tabular-nums text-[var(--text-secondary)]">{totalHours} / {TARGET} hours</p>
      </div>

      {/* Add / edit form */}
      {showAddForm && (
        <div className="my-4 rounded-lg p-4" style={{ background: "var(--accent-50)" }}>
          <h3 className="mb-3 text-sm font-medium text-[var(--text-primary)]">New entry</h3>
          <TimesheetForm onSubmit={handleAdd} onCancel={() => setShowAddForm(false)} isLoading={isSaving} />
        </div>
      )}
      {editingEntry && (
        <div className="my-4 rounded-lg p-4" style={{ background: "var(--page-bg)" }}>
          <h3 className="mb-3 text-sm font-medium text-[var(--text-primary)]">Edit {editingEntry.jira_ref}</h3>
          <TimesheetForm entry={editingEntry} onSubmit={handleUpdate} onCancel={() => setEditingEntryId(null)} isLoading={isSaving} />
        </div>
      )}

      {/* Column header */}
      {entries.length > 0 && (
        <div className="mt-4 flex items-center justify-between border-b pb-2 text-[11px] font-medium uppercase tracking-wide text-[var(--text-secondary)]" style={{ borderColor: "var(--border)" }}>
          <span>Task</span>
          <span>Hours / Source</span>
        </div>
      )}

      {/* Body */}
      {isLoading ? (
        <div className="space-y-3 py-4">
          <Skeleton className="h-12 w-full" />
          <Skeleton className="h-12 w-full" />
        </div>
      ) : entries.length === 0 && !showAddForm ? (
        <div
          className="my-5 flex flex-col items-center justify-center rounded-lg border border-dashed py-10 text-center"
          style={{ borderColor: "var(--border)" }}
        >
          <span className="text-[#C4CBDA]">{ClockIcon}</span>
          <p className="mt-3 text-sm font-medium text-[var(--text-primary)]">No entries for today</p>
          <p className="mt-0.5 text-xs text-[var(--text-secondary)]">Log your work to keep your timesheet complete.</p>
          <button onClick={() => setShowAddForm(true)} className="ds-btn-primary mt-4">
            {PlusIcon} Add time entry
          </button>
        </div>
      ) : (
        <div className="divide-y" style={{ borderColor: "var(--border)" }}>
          {entries.map((entry) => (
            <TimesheetEntryRow
              key={entry.id}
              entry={entry}
              onEdit={editingEntryId ? undefined : (e) => setEditingEntryId(e.id)}
              onDelete={editingEntryId ? undefined : handleDelete}
              deleting={deletingId === entry.id}
            />
          ))}
        </div>
      )}

      {/* Footer */}
      {entries.length > 0 && (
        <div className="mt-4 flex items-center justify-between border-t pt-4" style={{ borderColor: "var(--border)" }}>
          <div className="text-sm text-[var(--text-secondary)]">
            {entries.length} {entries.length === 1 ? "entry" : "entries"} · {totalHours}h total
          </div>
          {allApproved ? (
            <span className="text-sm font-medium" style={{ color: "var(--success)" }}>All entries approved</span>
          ) : (
            <button
              onClick={onSubmitTimesheet}
              disabled={isSaving || !hasDrafts}
              className="ds-btn-primary"
              title={!hasDrafts ? "No draft entries to submit" : undefined}
            >
              {isSaving ? "Submitting…" : "Submit timesheet"}
            </button>
          )}
        </div>
      )}
    </div>
  );
}
