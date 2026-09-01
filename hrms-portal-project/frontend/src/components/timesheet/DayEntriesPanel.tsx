"use client";

import { useState } from "react";
import type { TimesheetEntry, TimesheetCreate, TimesheetUpdate } from "@/lib/types";
import { TimesheetForm } from "./TimesheetForm";
import { TimesheetEntryRow } from "./TimesheetEntryRow";
import { Skeleton } from "@/components/shell/ui";

interface DayEntriesPanelProps {
  selectedDate: Date;
  entries: TimesheetEntry[];
  totalHours: number;
  onAddEntry: (data: TimesheetCreate) => Promise<void>;
  onUpdateEntry: (entryId: string, data: TimesheetUpdate) => Promise<void>;
  onDeleteEntry: (entryId: string) => Promise<void>;
  onSubmitDay: () => Promise<void>;
  isLoading?: boolean;
  isSaving?: boolean;
  /** External trigger (e.g. header "+ Log time") to open the add form. */
  addFormOpen?: boolean;
  onAddFormOpenChange?: (open: boolean) => void;
}

const TARGET = 8;

function formatDate(date: Date): string {
  return date.toLocaleDateString("en-US", {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
  });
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

export function DayEntriesPanel({
  selectedDate,
  entries,
  totalHours,
  onAddEntry,
  onUpdateEntry,
  onDeleteEntry,
  onSubmitDay,
  isLoading = false,
  isSaving = false,
  addFormOpen,
  onAddFormOpenChange,
}: DayEntriesPanelProps) {
  const [internalAdd, setInternalAdd] = useState(false);
  const showAddForm = addFormOpen ?? internalAdd;
  const setShowAddForm = (v: boolean) => {
    setInternalAdd(v);
    onAddFormOpenChange?.(v);
  };

  const [editingEntryId, setEditingEntryId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const dateStr = selectedDate.toISOString().split("T")[0];
  const hasDrafts = entries.some((e) => e.status === "draft");
  const allApproved = entries.length > 0 && entries.every((e) => e.status === "approved");
  const pct = Math.min((totalHours / TARGET) * 100, 100);
  const progressColor = totalHours >= TARGET ? "var(--success)" : "var(--accent-500)";

  async function handleAdd(data: TimesheetCreate | TimesheetUpdate) {
    const createData = data as TimesheetCreate;
    createData.entry_date = dateStr;
    await onAddEntry(createData);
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

  const editingEntry = editingEntryId ? entries.find((e) => e.id === editingEntryId) : undefined;

  return (
    <section className="ds-card flex h-full flex-col">
      {/* Header */}
      <div className="px-5 pt-5 pb-4 border-b" style={{ borderColor: "var(--border)" }}>
        <h2 className="text-base font-semibold text-[var(--text-primary)]">
          {formatDate(selectedDate)}
        </h2>
        <p className="text-sm text-[var(--text-secondary)] mt-0.5">
          {entries.length} {entries.length === 1 ? "entry" : "entries"} · {totalHours}h total
        </p>

        {/* Progress bar: hours / 8 */}
        <div className="mt-3">
          <div className="h-1 w-full rounded-full" style={{ background: "#EEF0F5" }}>
            <div className="h-full rounded-full transition-all" style={{ width: `${pct}%`, background: progressColor }} />
          </div>
          <p className="mt-1 text-[11px] text-[var(--text-secondary)] tabular-nums">
            {totalHours} / {TARGET} hours
          </p>
        </div>

        {/* Full-width add button */}
        {!showAddForm && !editingEntryId && (
          <button onClick={() => setShowAddForm(true)} className="ds-btn-primary mt-3 w-full">
            {PlusIcon} Add time entry
          </button>
        )}
      </div>

      {/* Body */}
      <div className="flex-1 overflow-y-auto px-5">
        {isLoading ? (
          <div className="space-y-3 py-4">
            <Skeleton className="h-12 w-full" />
            <Skeleton className="h-12 w-full" />
            <Skeleton className="h-12 w-2/3" />
          </div>
        ) : (
          <>
            {showAddForm && (
              <div className="my-4 rounded-lg p-4" style={{ background: "var(--accent-50)" }}>
                <h3 className="mb-3 text-sm font-medium text-[var(--text-primary)]">New entry</h3>
                <TimesheetForm onSubmit={handleAdd} onCancel={() => setShowAddForm(false)} isLoading={isSaving} />
              </div>
            )}

            {editingEntry && (
              <div className="my-4 rounded-lg p-4" style={{ background: "var(--page-bg)" }}>
                <h3 className="mb-3 text-sm font-medium text-[var(--text-primary)]">
                  Edit {editingEntry.jira_ref}
                </h3>
                <TimesheetForm
                  entry={editingEntry}
                  onSubmit={handleUpdate}
                  onCancel={() => setEditingEntryId(null)}
                  isLoading={isSaving}
                />
              </div>
            )}

            {entries.length === 0 && !showAddForm ? (
              <div
                className="my-5 flex flex-col items-center justify-center rounded-lg border border-dashed py-10 text-center"
                style={{ borderColor: "var(--border)" }}
              >
                <span className="text-[#C4CBDA]">{ClockIcon}</span>
                <p className="mt-3 text-sm font-medium text-[var(--text-primary)]">No entries for this day</p>
                <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
                  Log your work to keep your timesheet complete.
                </p>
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
          </>
        )}
      </div>

      {/* Footer */}
      <div className="border-t px-5 py-3" style={{ borderColor: "var(--border)", background: "var(--page-bg)" }}>
        <div className="flex items-center justify-between">
          <div>
            <span className="text-[11px] uppercase tracking-wide text-[var(--text-secondary)]">Hours added</span>
            <div className="text-lg font-bold tabular-nums text-[var(--text-primary)]">
              {totalHours} <span className="text-sm font-normal text-[var(--text-secondary)]">of {TARGET}</span>
            </div>
          </div>
          {allApproved ? (
            <span className="text-sm font-medium" style={{ color: "var(--success)" }}>Approved</span>
          ) : (
            <button
              onClick={onSubmitDay}
              disabled={isSaving || !hasDrafts}
              className="ds-btn-primary"
              title={!hasDrafts ? "No draft entries to submit" : undefined}
            >
              Submit timesheet
            </button>
          )}
        </div>
      </div>
    </section>
  );
}
