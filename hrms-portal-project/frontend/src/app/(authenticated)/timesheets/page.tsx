"use client";

import { useState, useEffect, useCallback } from "react";
import { Card, CardHeader, CardContent, Button } from "@/components/ui";
import { TimesheetForm, TimesheetList, TimesheetFilters, ConfirmDialog } from "@/components/timesheet";
import { api, ApiRequestError } from "@/lib/api";
import type {
  TimesheetEntry,
  TimesheetCreate,
  TimesheetUpdate,
  PaginatedResult,
} from "@/lib/types";

interface Filters {
  start_date?: string;
  end_date?: string;
  search?: string;
}

export default function TimesheetsPage() {
  const [entries, setEntries] = useState<TimesheetEntry[]>([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [total, setTotal] = useState(0);
  const [filters, setFilters] = useState<Filters>({});
  const [isLoading, setIsLoading] = useState(false);
  const [isSaving, setIsSaving] = useState(false);

  // Form mode state
  const [showForm, setShowForm] = useState(false);
  const [editingEntry, setEditingEntry] = useState<TimesheetEntry | null>(null);

  // Delete confirmation state
  const [deleteTarget, setDeleteTarget] = useState<TimesheetEntry | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const fetchEntries = useCallback(async () => {
    setIsLoading(true);
    try {
      const params = new URLSearchParams();
      params.set("page", String(page));
      params.set("page_size", "50");
      if (filters.start_date) params.set("start_date", filters.start_date);
      if (filters.end_date) params.set("end_date", filters.end_date);
      if (filters.search) params.set("search", filters.search);

      const result = await api.get<PaginatedResult<TimesheetEntry>>(
        `/timesheets?${params.toString()}`
      );
      setEntries(result.items);
      setTotalPages(result.pages);
      setTotal(result.total);
    } catch (err) {
      // Silently handle - entries will be empty
      console.error("Failed to fetch timesheets:", err);
    } finally {
      setIsLoading(false);
    }
  }, [page, filters]);

  useEffect(() => {
    fetchEntries();
  }, [fetchEntries]);

  // Create a new entry
  async function handleCreate(data: TimesheetCreate | TimesheetUpdate) {
    setIsSaving(true);
    try {
      await api.post<TimesheetEntry>("/timesheets", data);
      setShowForm(false);
      setPage(1); // Go back to first page to see the new entry
      await fetchEntries();
    } catch (err) {
      if (err instanceof ApiRequestError && err.errors) {
        // Re-throw with field-level errors for the form to display
        throw new Error(err.errors.map((e) => `${e.field}: ${e.message}`).join(", "));
      }
      throw err;
    } finally {
      setIsSaving(false);
    }
  }

  // Update an existing entry
  async function handleUpdate(data: TimesheetCreate | TimesheetUpdate) {
    if (!editingEntry) return;
    setIsSaving(true);
    try {
      await api.put<TimesheetEntry>(`/timesheets/${editingEntry.id}`, data);
      setEditingEntry(null);
      await fetchEntries();
    } catch (err) {
      if (err instanceof ApiRequestError) {
        if (err.status === 409) {
          throw new Error("This entry has been approved and cannot be modified.");
        }
        if (err.status === 403) {
          throw new Error("You do not have permission to edit this entry.");
        }
        if (err.errors) {
          throw new Error(err.errors.map((e) => `${e.field}: ${e.message}`).join(", "));
        }
      }
      throw err;
    } finally {
      setIsSaving(false);
    }
  }

  // Delete an entry
  async function handleDelete() {
    if (!deleteTarget) return;
    setIsDeleting(true);
    try {
      await api.delete(`/timesheets/${deleteTarget.id}`);
      setDeleteTarget(null);
      await fetchEntries();
    } catch (err) {
      if (err instanceof ApiRequestError) {
        if (err.status === 409) {
          alert("This entry has been approved and cannot be deleted.");
        } else if (err.status === 403) {
          alert("You do not have permission to delete this entry.");
        } else {
          alert(err.message || "Failed to delete entry.");
        }
      }
      setDeleteTarget(null);
    } finally {
      setIsDeleting(false);
    }
  }

  function handleFilterChange(newFilters: Filters) {
    setFilters(newFilters);
    setPage(1); // Reset to first page when filters change
  }

  function handleEdit(entry: TimesheetEntry) {
    setEditingEntry(entry);
    setShowForm(false); // Close create form if open
  }

  function handleCancelEdit() {
    setEditingEntry(null);
  }

  return (
    <div className="space-y-6">
      {/* Page header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <h1 className="text-2xl font-bold text-gray-900">Timesheet Management</h1>
        {!showForm && !editingEntry && (
          <Button onClick={() => setShowForm(true)}>
            Add Entry
          </Button>
        )}
      </div>

      {/* Create Form */}
      {showForm && (
        <Card>
          <CardHeader>
            <h2 className="text-lg font-semibold text-gray-900">New Timesheet Entry</h2>
          </CardHeader>
          <CardContent>
            <TimesheetForm
              onSubmit={handleCreate}
              onCancel={() => setShowForm(false)}
              isLoading={isSaving}
            />
          </CardContent>
        </Card>
      )}

      {/* Edit Form */}
      {editingEntry && (
        <Card>
          <CardHeader>
            <h2 className="text-lg font-semibold text-gray-900">
              Edit Entry — {editingEntry.jira_ref}
            </h2>
          </CardHeader>
          <CardContent>
            <TimesheetForm
              entry={editingEntry}
              onSubmit={handleUpdate}
              onCancel={handleCancelEdit}
              isLoading={isSaving}
            />
          </CardContent>
        </Card>
      )}

      {/* Filters */}
      <Card>
        <CardContent>
          <TimesheetFilters onFilter={handleFilterChange} isLoading={isLoading} />
        </CardContent>
      </Card>

      {/* Entry List */}
      <Card>
        <CardHeader>
          <h2 className="text-lg font-semibold text-gray-900">Your Entries</h2>
        </CardHeader>
        <CardContent>
          <TimesheetList
            entries={entries}
            page={page}
            totalPages={totalPages}
            total={total}
            onPageChange={setPage}
            onEdit={handleEdit}
            onDelete={setDeleteTarget}
            isLoading={isLoading}
          />
        </CardContent>
      </Card>

      {/* Delete Confirmation Dialog */}
      <ConfirmDialog
        open={!!deleteTarget}
        title="Delete Timesheet Entry"
        message={
          deleteTarget
            ? `Are you sure you want to delete the entry for "${deleteTarget.jira_ref}" on ${deleteTarget.entry_date}? This action cannot be undone.`
            : ""
        }
        confirmLabel="Delete"
        cancelLabel="Cancel"
        variant="danger"
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
        isLoading={isDeleting}
      />
    </div>
  );
}
