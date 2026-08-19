"use client";

import { useState } from "react";
import { Button } from "@/components/ui";
import type { TimesheetEntry, TimesheetCreate, TimesheetUpdate } from "@/lib/types";
import { TimesheetForm } from "./TimesheetForm";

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
}

function formatDate(date: Date): string {
  return date.toLocaleDateString("en-US", {
    weekday: "long",
    year: "numeric",
    month: "long",
    day: "numeric",
  });
}

function getStatusBadgeClasses(status: string): string {
  switch (status) {
    case "approved":
      return "bg-green-100 text-green-800";
    case "submitted":
      return "bg-blue-100 text-blue-800";
    default:
      return "bg-gray-100 text-gray-800";
  }
}

function getSourceBadgeClasses(source: string): string {
  switch (source) {
    case "ai_suggested":
    case "ai_agent":
      return "bg-purple-100 text-purple-800";
    case "teams":
      return "bg-indigo-100 text-indigo-800";
    default:
      return "bg-gray-100 text-gray-600";
  }
}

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
}: DayEntriesPanelProps) {
  const [showAddForm, setShowAddForm] = useState(false);
  const [editingEntryId, setEditingEntryId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const dateStr = selectedDate.toISOString().split("T")[0];
  const hasUnsubmittedEntries = entries.some((e) => e.status === "draft");
  const allApproved = entries.length > 0 && entries.every((e) => e.status === "approved");

  async function handleAdd(data: TimesheetCreate | TimesheetUpdate) {
    const createData = data as TimesheetCreate;
    // Override the date to be the selected date
    createData.entry_date = dateStr;
    await onAddEntry(createData);
    setShowAddForm(false);
  }

  async function handleUpdate(data: TimesheetCreate | TimesheetUpdate) {
    if (!editingEntryId) return;
    await onUpdateEntry(editingEntryId, data as TimesheetUpdate);
    setEditingEntryId(null);
  }

  async function handleDelete(entryId: string) {
    setDeletingId(entryId);
    try {
      await onDeleteEntry(entryId);
    } finally {
      setDeletingId(null);
    }
  }

  const editingEntry = editingEntryId
    ? entries.find((e) => e.id === editingEntryId)
    : undefined;

  return (
    <div className="bg-white rounded-lg border border-gray-200 shadow-sm h-full flex flex-col">
      {/* Header */}
      <div className="px-4 py-3 border-b border-gray-200">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-semibold text-gray-900">
              {formatDate(selectedDate)}
            </h2>
            <p className="text-sm text-gray-600 mt-0.5">
              {entries.length} {entries.length === 1 ? "entry" : "entries"} • {totalHours}h total
            </p>
          </div>
          <div className="flex items-center gap-2">
            {!showAddForm && !editingEntryId && (
              <Button size="sm" onClick={() => setShowAddForm(true)}>
                + Add time entry
              </Button>
            )}
          </div>
        </div>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-4">
        {isLoading ? (
          <div className="flex items-center justify-center py-12">
            <div className="text-gray-600 animate-pulse">Loading entries...</div>
          </div>
        ) : (
          <div className="space-y-4">
            {/* Add Entry Form */}
            {showAddForm && (
              <div className="p-4 bg-gray-50 rounded-lg border border-gray-200">
                <h3 className="text-sm font-medium text-gray-700 mb-3">New Entry</h3>
                <TimesheetForm
                  onSubmit={handleAdd}
                  onCancel={() => setShowAddForm(false)}
                  isLoading={isSaving}
                />
              </div>
            )}

            {/* Edit Entry Form */}
            {editingEntry && (
              <div className="p-4 bg-blue-50 rounded-lg border border-blue-200">
                <h3 className="text-sm font-medium text-blue-700 mb-3">
                  Edit Entry — {editingEntry.jira_ref}
                </h3>
                <TimesheetForm
                  entry={editingEntry}
                  onSubmit={handleUpdate}
                  onCancel={() => setEditingEntryId(null)}
                  isLoading={isSaving}
                />
              </div>
            )}

            {/* Entry List */}
            {entries.length === 0 && !showAddForm ? (
              <div className="text-center py-12">
                <div className="text-4xl mb-3">📝</div>
                <p className="text-gray-600 text-sm">No entries for this day yet.</p>
                <p className="text-gray-500 text-xs mt-1">
                  Click &quot;Add time entry&quot; or use the AI Chat to log your work.
                </p>
              </div>
            ) : (
              <div className="space-y-2">
                {entries.map((entry) => (
                  <div
                    key={entry.id}
                    className={`p-3 rounded-lg border ${
                      editingEntryId === entry.id
                        ? "border-blue-300 bg-blue-50/50"
                        : "border-gray-200 bg-white hover:bg-gray-50"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-mono text-sm font-medium text-gray-900">
                            {entry.jira_ref}
                          </span>
                          <span
                            className={`inline-block px-2 py-0.5 rounded-full text-xs font-medium ${getStatusBadgeClasses(
                              entry.status
                            )}`}
                          >
                            {entry.status}
                          </span>
                          <span
                            className={`inline-block px-2 py-0.5 rounded-full text-xs font-medium ${getSourceBadgeClasses(
                              entry.source
                            )}`}
                          >
                            {entry.source === "ai_suggested" || entry.source === "ai_agent"
                              ? "AI"
                              : entry.source}
                          </span>
                        </div>
                        <p className="text-sm text-gray-600 mt-1 line-clamp-2">
                          {entry.description}
                        </p>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        <span className="text-lg font-semibold text-gray-900">
                          {entry.hours}h
                        </span>
                        {entry.status !== "approved" && !editingEntryId && (
                          <div className="flex items-center gap-1">
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => setEditingEntryId(entry.id)}
                              aria-label={`Edit ${entry.jira_ref}`}
                            >
                              ✏️
                            </Button>
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => handleDelete(entry.id)}
                              disabled={deletingId === entry.id}
                              aria-label={`Delete ${entry.jira_ref}`}
                              className="text-red-600 hover:text-red-700 hover:bg-red-50"
                            >
                              {deletingId === entry.id ? "..." : "🗑️"}
                            </Button>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Footer with summary and submit */}
      <div className="px-4 py-3 border-t border-gray-200 bg-gray-50">
        <div className="flex items-center justify-between">
          <div className="text-sm">
            <span className="text-gray-600">Hours Added</span>
            <div className="text-2xl font-bold text-gray-900">
              {totalHours} <span className="text-lg font-normal text-gray-500">of 8</span>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {allApproved ? (
              <span className="text-sm text-green-600 font-medium">✓ All entries approved</span>
            ) : hasUnsubmittedEntries ? (
              <Button
                onClick={onSubmitDay}
                disabled={isSaving || entries.length === 0}
              >
                {isSaving ? "Submitting..." : "Submit Timesheet"}
              </Button>
            ) : (
              <span className="text-sm text-blue-600 font-medium">📤 Submitted for approval</span>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
