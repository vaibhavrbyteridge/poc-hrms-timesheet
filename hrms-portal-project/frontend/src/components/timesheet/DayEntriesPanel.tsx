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
    month: "long",
    day: "numeric",
    year: "numeric",
  });
}

function getStatusBadge(status: string): { bg: string; text: string } {
  switch (status) {
    case "approved":
      return { bg: "bg-green-100", text: "text-green-700" };
    case "submitted":
      return { bg: "bg-blue-100", text: "text-blue-700" };
    default:
      return { bg: "bg-gray-100", text: "text-gray-700" };
  }
}

function getSourceBadge(source: string): { bg: string; text: string } {
  switch (source) {
    case "ai_suggested":
    case "ai_agent":
      return { bg: "bg-purple-100", text: "text-purple-700" };
    case "teams":
      return { bg: "bg-indigo-100", text: "text-indigo-700" };
    default:
      return { bg: "bg-gray-100", text: "text-gray-600" };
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
      <div className="px-4 py-4 border-b border-gray-200">
        <div className="flex items-start justify-between">
          <div>
            <h2 className="text-base font-semibold text-navy-900">
              {formatDate(selectedDate)}
            </h2>
            <p className="text-sm text-gray-500 mt-0.5">
              {entries.length} {entries.length === 1 ? "entry" : "entries"} • {totalHours}h total
            </p>
          </div>
          {!showAddForm && !editingEntryId && (
            <Button size="sm" onClick={() => setShowAddForm(true)}>
              + Add time entry
            </Button>
          )}
        </div>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto">
        {isLoading ? (
          <div className="flex items-center justify-center py-12">
            <div className="text-gray-500 animate-pulse">Loading entries...</div>
          </div>
        ) : (
          <div>
            {/* Add Entry Form */}
            {showAddForm && (
              <div className="p-4 bg-blue-50 border-b border-blue-100">
                <h3 className="text-sm font-medium text-blue-800 mb-3">New Entry</h3>
                <TimesheetForm
                  onSubmit={handleAdd}
                  onCancel={() => setShowAddForm(false)}
                  isLoading={isSaving}
                />
              </div>
            )}

            {/* Edit Entry Form */}
            {editingEntry && (
              <div className="p-4 bg-yellow-50 border-b border-yellow-100">
                <h3 className="text-sm font-medium text-yellow-800 mb-3">
                  Edit: {editingEntry.jira_ref}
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
              <div className="text-center py-12 px-4">
                <div className="w-12 h-12 mx-auto mb-2 rounded-full bg-gray-100 flex items-center justify-center">
                  <svg className="w-6 h-6 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                  </svg>
                </div>
                <p className="text-gray-600 text-sm">No entries for this day.</p>
                <p className="text-gray-400 text-xs mt-1">
                  Click &quot;Add time entry&quot; to log your work.
                </p>
              </div>
            ) : (
              <div className="divide-y divide-gray-100">
                {entries.map((entry) => {
                  const statusBadge = getStatusBadge(entry.status);
                  const sourceBadge = getSourceBadge(entry.source);

                  return (
                    <div
                      key={entry.id}
                      className={`px-4 py-3 hover:bg-gray-50 transition-colors ${
                        editingEntryId === entry.id ? "bg-yellow-50/50" : ""
                      }`}
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="font-mono text-sm font-semibold text-navy-900">
                              {entry.jira_ref}
                            </span>
                            <span
                              className={`inline-block px-2 py-0.5 rounded text-xs font-medium ${statusBadge.bg} ${statusBadge.text}`}
                            >
                              {entry.status}
                            </span>
                            <span
                              className={`inline-block px-2 py-0.5 rounded text-xs font-medium ${sourceBadge.bg} ${sourceBadge.text}`}
                            >
                              {entry.source === "ai_suggested" || entry.source === "ai_agent"
                                ? "AI"
                                : entry.source}
                            </span>
                          </div>
                          <p className="text-sm text-gray-600 mt-1 line-clamp-1">
                            {entry.description}
                          </p>
                        </div>
                        <div className="flex items-center gap-3 shrink-0">
                          <span className="text-lg font-bold text-navy-900">
                            {entry.hours}h
                          </span>
                          {entry.status !== "approved" && !editingEntryId && (
                            <div className="flex items-center gap-0.5">
                              <button
                                onClick={() => setEditingEntryId(entry.id)}
                                className="p-1.5 text-gray-500 hover:text-primary-600 hover:bg-primary-50 rounded transition-colors"
                                aria-label={`Edit ${entry.jira_ref}`}
                              >
                                ✏️
                              </button>
                              <button
                                onClick={() => handleDelete(entry.id)}
                                disabled={deletingId === entry.id}
                                className="p-1.5 text-gray-500 hover:text-red-600 hover:bg-red-50 rounded transition-colors disabled:opacity-50"
                                aria-label={`Delete ${entry.jira_ref}`}
                              >
                                🗑️
                              </button>
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Footer */}
      <div className="px-4 py-3 border-t border-gray-200 bg-gray-50">
        <div className="flex items-center justify-between">
          <div>
            <span className="text-xs text-gray-500 uppercase tracking-wide">Hours Added</span>
            <div className="text-xl font-bold text-navy-900">
              {totalHours} <span className="text-base font-normal text-gray-400">of 8</span>
            </div>
          </div>
          <div>
            {allApproved ? (
              <span className="text-sm text-green-600 font-medium">✓ Approved</span>
            ) : hasUnsubmittedEntries ? (
              <Button
                onClick={onSubmitDay}
                disabled={isSaving || entries.length === 0}
              >
                Submit Timesheet
              </Button>
            ) : entries.length > 0 ? (
              <span className="text-sm text-blue-600 font-medium">📤 Submitted</span>
            ) : null}
          </div>
        </div>
      </div>
    </div>
  );
}
