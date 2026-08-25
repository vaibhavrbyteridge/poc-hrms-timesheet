"use client";

import { useState } from "react";
import { Button } from "@/components/ui";
import type { TimesheetEntry, TimesheetCreate, TimesheetUpdate } from "@/lib/types";

interface DailyEntryViewProps {
  entries: TimesheetEntry[];
  totalHours: number;
  onAddEntry: (data: TimesheetCreate) => Promise<void>;
  onUpdateEntry: (entryId: string, data: TimesheetUpdate) => Promise<void>;
  onDeleteEntry: (entryId: string) => Promise<void>;
  onSubmitTimesheet: () => Promise<void>;
  isLoading?: boolean;
  isSaving?: boolean;
}

interface EditingRow {
  id: string | null;
  jira_ref: string;
  description: string;
  hours: string;
}

function formatToday(): string {
  const today = new Date();
  return today.toLocaleDateString("en-US", {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
  });
}

function getTodayDateString(): string {
  return new Date().toISOString().split("T")[0];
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

const EMPTY_ROW: EditingRow = {
  id: null,
  jira_ref: "",
  description: "",
  hours: "",
};

export function DailyEntryView({
  entries,
  totalHours,
  onAddEntry,
  onUpdateEntry,
  onDeleteEntry,
  onSubmitTimesheet,
  isLoading = false,
  isSaving = false,
}: DailyEntryViewProps) {
  const [newRow, setNewRow] = useState<EditingRow | null>(null);
  const [editingRow, setEditingRow] = useState<EditingRow | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const hasUnsubmittedEntries = entries.some((e) => e.status === "draft");
  const allApproved = entries.length > 0 && entries.every((e) => e.status === "approved");
  const todayStr = getTodayDateString();

  async function handleAddNew() {
    if (!newRow || !newRow.jira_ref || !newRow.hours) return;

    try {
      await onAddEntry({
        entry_date: todayStr,
        jira_ref: newRow.jira_ref.toUpperCase(),
        description: newRow.description || "-",
        hours: parseFloat(newRow.hours),
        source: "web",
      });
      setNewRow(null);
    } catch (err) {
      console.error("Failed to add entry:", err);
    }
  }

  async function handleSaveEdit() {
    if (!editingRow || !editingRow.id) return;

    try {
      await onUpdateEntry(editingRow.id, {
        jira_ref: editingRow.jira_ref.toUpperCase(),
        description: editingRow.description,
        hours: parseFloat(editingRow.hours),
      });
      setEditingRow(null);
    } catch (err) {
      console.error("Failed to update entry:", err);
    }
  }

  async function handleDelete(entryId: string) {
    setDeletingId(entryId);
    try {
      await onDeleteEntry(entryId);
    } finally {
      setDeletingId(null);
    }
  }

  function startEdit(entry: TimesheetEntry) {
    setEditingRow({
      id: entry.id,
      jira_ref: entry.jira_ref,
      description: entry.description,
      hours: String(entry.hours),
    });
    setNewRow(null);
  }

  function startAddNew() {
    setNewRow({ ...EMPTY_ROW });
    setEditingRow(null);
  }

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-12">
        <div className="text-gray-600 animate-pulse">Loading today&apos;s entries...</div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm text-gray-600">
            Add time entries, then submit your timesheet when it&apos;s ready.
          </p>
        </div>
        <div className="flex items-center gap-3">
          {hasUnsubmittedEntries && (
            <Button
              variant="secondary"
              onClick={onSubmitTimesheet}
              disabled={isSaving}
            >
              Review timesheet
            </Button>
          )}
          <Button onClick={startAddNew} disabled={!!newRow || isSaving}>
            + Add time entry
          </Button>
        </div>
      </div>

      {/* Period indicator */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 text-sm text-gray-700">
          <span className="font-medium">Period</span>
          <span className="px-2 py-1 bg-gray-100 rounded text-gray-700">
            {formatToday()}
          </span>
        </div>
        <div className="text-right">
          <span className="text-sm text-gray-600">Hours Added</span>
          <div className="text-2xl font-bold text-navy-900">
            {totalHours} <span className="text-lg font-normal text-gray-500">of 8</span>
          </div>
        </div>
      </div>

      {/* Table */}
      <div className="border border-gray-200 rounded-lg overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 border-b border-gray-200">
            <tr>
              <th className="w-10 px-4 py-3 text-left">
                <input type="checkbox" className="rounded border-gray-300" disabled />
              </th>
              <th className="px-4 py-3 text-left font-medium text-gray-700">Jira Ref</th>
              <th className="px-4 py-3 text-left font-medium text-gray-700">Description</th>
              <th className="px-4 py-3 text-left font-medium text-gray-700 w-24">Hours</th>
              <th className="px-4 py-3 text-left font-medium text-gray-700 w-28">Status</th>
              <th className="px-4 py-3 text-left font-medium text-gray-700 w-24">Source</th>
              <th className="px-4 py-3 text-right font-medium text-gray-700 w-24">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {/* New entry row */}
            {newRow && (
              <tr className="bg-blue-50">
                <td className="px-4 py-3">
                  <input type="checkbox" className="rounded border-gray-300" disabled />
                </td>
                <td className="px-4 py-3">
                  <input
                    type="text"
                    placeholder="DEV-123"
                    value={newRow.jira_ref}
                    onChange={(e) => setNewRow({ ...newRow, jira_ref: e.target.value.toUpperCase() })}
                    className="w-full px-2 py-1 border border-gray-300 rounded text-sm focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                    autoFocus
                  />
                </td>
                <td className="px-4 py-3">
                  <input
                    type="text"
                    placeholder="What did you work on?"
                    value={newRow.description}
                    onChange={(e) => setNewRow({ ...newRow, description: e.target.value })}
                    className="w-full px-2 py-1 border border-gray-300 rounded text-sm focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                  />
                </td>
                <td className="px-4 py-3">
                  <input
                    type="number"
                    placeholder="1.0"
                    step="0.25"
                    min="0.25"
                    max="24"
                    value={newRow.hours}
                    onChange={(e) => setNewRow({ ...newRow, hours: e.target.value })}
                    className="w-full px-2 py-1 border border-gray-300 rounded text-sm focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                  />
                </td>
                <td className="px-4 py-3">
                  <span className="inline-block px-2 py-1 rounded-full text-xs font-medium bg-gray-100 text-gray-700">
                    draft
                  </span>
                </td>
                <td className="px-4 py-3">
                  <span className="inline-block px-2 py-1 rounded-full text-xs font-medium bg-gray-100 text-gray-600">
                    web
                  </span>
                </td>
                <td className="px-4 py-3 text-right">
                  <div className="flex items-center justify-end gap-1">
                    <button
                      onClick={handleAddNew}
                      disabled={!newRow.jira_ref || !newRow.hours || isSaving}
                      className="p-1.5 text-green-600 hover:bg-green-100 rounded disabled:opacity-50"
                      title="Save"
                    >
                      ✓
                    </button>
                    <button
                      onClick={() => setNewRow(null)}
                      className="p-1.5 text-red-600 hover:bg-red-100 rounded"
                      title="Cancel"
                    >
                      ✕
                    </button>
                  </div>
                </td>
              </tr>
            )}

            {/* Existing entries */}
            {entries.map((entry) => {
              const isEditing = editingRow?.id === entry.id;
              const statusBadge = getStatusBadge(entry.status);
              const sourceBadge = getSourceBadge(entry.source);

              if (isEditing) {
                return (
                  <tr key={entry.id} className="bg-yellow-50">
                    <td className="px-4 py-3">
                      <input type="checkbox" className="rounded border-gray-300" disabled />
                    </td>
                    <td className="px-4 py-3">
                      <input
                        type="text"
                        value={editingRow.jira_ref}
                        onChange={(e) => setEditingRow({ ...editingRow, jira_ref: e.target.value.toUpperCase() })}
                        className="w-full px-2 py-1 border border-gray-300 rounded text-sm focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                      />
                    </td>
                    <td className="px-4 py-3">
                      <input
                        type="text"
                        value={editingRow.description}
                        onChange={(e) => setEditingRow({ ...editingRow, description: e.target.value })}
                        className="w-full px-2 py-1 border border-gray-300 rounded text-sm focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                      />
                    </td>
                    <td className="px-4 py-3">
                      <input
                        type="number"
                        step="0.25"
                        min="0.25"
                        max="24"
                        value={editingRow.hours}
                        onChange={(e) => setEditingRow({ ...editingRow, hours: e.target.value })}
                        className="w-full px-2 py-1 border border-gray-300 rounded text-sm focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                      />
                    </td>
                    <td className="px-4 py-3">
                      <span className={`inline-block px-2 py-1 rounded-full text-xs font-medium ${statusBadge.bg} ${statusBadge.text}`}>
                        {entry.status}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className={`inline-block px-2 py-1 rounded-full text-xs font-medium ${sourceBadge.bg} ${sourceBadge.text}`}>
                        {entry.source === "ai_suggested" || entry.source === "ai_agent" ? "AI" : entry.source}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="flex items-center justify-end gap-1">
                        <button
                          onClick={handleSaveEdit}
                          disabled={isSaving}
                          className="p-1.5 text-green-600 hover:bg-green-100 rounded disabled:opacity-50"
                          title="Save"
                        >
                          ✓
                        </button>
                        <button
                          onClick={() => setEditingRow(null)}
                          className="p-1.5 text-red-600 hover:bg-red-100 rounded"
                          title="Cancel"
                        >
                          ✕
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              }

              return (
                <tr key={entry.id} className="hover:bg-gray-50">
                  <td className="px-4 py-3">
                    <input type="checkbox" className="rounded border-gray-300" />
                  </td>
                  <td className="px-4 py-3">
                    <span className="font-mono text-sm font-medium text-navy-900">
                      {entry.jira_ref}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-gray-700 max-w-xs truncate" title={entry.description}>
                    {entry.description}
                  </td>
                  <td className="px-4 py-3 font-medium text-navy-900">
                    {entry.hours}
                  </td>
                  <td className="px-4 py-3">
                    <span className={`inline-block px-2 py-1 rounded-full text-xs font-medium ${statusBadge.bg} ${statusBadge.text}`}>
                      {entry.status}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <span className={`inline-block px-2 py-1 rounded-full text-xs font-medium ${sourceBadge.bg} ${sourceBadge.text}`}>
                      {entry.source === "ai_suggested" || entry.source === "ai_agent" ? "AI" : entry.source}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    {entry.status !== "approved" && (
                      <div className="flex items-center justify-end gap-1">
                        <button
                          onClick={() => startEdit(entry)}
                          className="p-1.5 text-primary-600 hover:bg-primary-100 rounded"
                          title="Edit"
                        >
                          ✏️
                        </button>
                        <button
                          onClick={() => handleDelete(entry.id)}
                          disabled={deletingId === entry.id}
                          className="p-1.5 text-red-600 hover:bg-red-100 rounded disabled:opacity-50"
                          title="Delete"
                        >
                          🗑️
                        </button>
                      </div>
                    )}
                  </td>
                </tr>
              );
            })}

            {/* Empty state */}
            {entries.length === 0 && !newRow && (
              <tr>
                <td colSpan={7} className="px-4 py-12 text-center text-gray-500">
                  <div className="w-16 h-16 mx-auto mb-3 rounded-full bg-gray-100 flex items-center justify-center">
                    <svg className="w-8 h-8 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                    </svg>
                  </div>
                  <p>No entries for today yet.</p>
                  <p className="text-sm mt-1">Click &quot;Add time entry&quot; to get started.</p>
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Footer */}
      {entries.length > 0 && (
        <div className="flex items-center justify-between pt-4 border-t border-gray-200">
          <div className="text-sm text-gray-600">
            {entries.length} {entries.length === 1 ? "entry" : "entries"} • {totalHours}h total
          </div>
          <div>
            {allApproved ? (
              <span className="text-sm text-green-600 font-medium">✓ All entries approved</span>
            ) : hasUnsubmittedEntries ? (
              <Button onClick={onSubmitTimesheet} disabled={isSaving}>
                {isSaving ? "Submitting..." : "Submit Timesheet"}
              </Button>
            ) : (
              <span className="text-sm text-blue-600 font-medium">📤 Submitted for approval</span>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
