"use client";

import { useState, useEffect, useCallback, useMemo } from "react";
import { Card, CardHeader, CardContent, Button } from "@/components/ui";
import {
  CalendarView,
  DayEntriesPanel,
  TimesheetForm,
  TimesheetList,
  TimesheetFilters,
  ConfirmDialog,
} from "@/components/timesheet";
import { api, ApiRequestError } from "@/lib/api";
import type {
  TimesheetEntry,
  TimesheetCreate,
  TimesheetUpdate,
  PaginatedResult,
} from "@/lib/types";

type ViewMode = "calendar" | "list";

interface Filters {
  start_date?: string;
  end_date?: string;
  search?: string;
}

function formatDateKey(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function getMonthDateRange(year: number, month: number): { start: string; end: string } {
  const start = `${year}-${String(month + 1).padStart(2, "0")}-01`;
  const lastDay = new Date(year, month + 1, 0).getDate();
  const end = `${year}-${String(month + 1).padStart(2, "0")}-${String(lastDay).padStart(2, "0")}`;
  return { start, end };
}

export default function TimesheetsPage() {
  const [viewMode, setViewMode] = useState<ViewMode>("calendar");
  const [selectedDate, setSelectedDate] = useState(new Date());
  const [monthEntries, setMonthEntries] = useState<TimesheetEntry[]>([]);
  const [isLoadingMonth, setIsLoadingMonth] = useState(false);

  // List view state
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

  // Calculate entries by date for the calendar view
  const entriesByDate = useMemo(() => {
    const result: Record<string, { totalHours: number; entryCount: number }> = {};
    for (const entry of monthEntries) {
      const dateKey = entry.entry_date;
      if (!result[dateKey]) {
        result[dateKey] = { totalHours: 0, entryCount: 0 };
      }
      result[dateKey].totalHours += Number(entry.hours);
      result[dateKey].entryCount += 1;
    }
    return result;
  }, [monthEntries]);

  // Get entries for selected date
  const selectedDateKey = formatDateKey(selectedDate);
  const selectedDateEntries = useMemo(() => {
    return monthEntries.filter((e) => e.entry_date === selectedDateKey);
  }, [monthEntries, selectedDateKey]);

  const selectedDateTotalHours = useMemo(() => {
    return selectedDateEntries.reduce((sum, e) => sum + Number(e.hours), 0);
  }, [selectedDateEntries]);

  // Fetch entries for a month range (for calendar view)
  const fetchMonthEntries = useCallback(async (year: number, month: number) => {
    setIsLoadingMonth(true);
    try {
      const { start, end } = getMonthDateRange(year, month);
      const params = new URLSearchParams();
      params.set("page", "1");
      params.set("page_size", "50");
      params.set("start_date", start);
      params.set("end_date", end);

      const result = await api.get<PaginatedResult<TimesheetEntry>>(
        `/timesheets?${params.toString()}`
      );
      setMonthEntries(result.items);
    } catch (err) {
      console.error("Failed to fetch month entries:", err);
      setMonthEntries([]);
    } finally {
      setIsLoadingMonth(false);
    }
  }, []);

  // Fetch entries for list view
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
      console.error("Failed to fetch timesheets:", err);
    } finally {
      setIsLoading(false);
    }
  }, [page, filters]);

  // Initial load
  useEffect(() => {
    if (viewMode === "calendar") {
      fetchMonthEntries(selectedDate.getFullYear(), selectedDate.getMonth());
    } else {
      fetchEntries();
    }
  }, [viewMode, fetchMonthEntries, fetchEntries, selectedDate]);

  function handleMonthChange(year: number, month: number) {
    fetchMonthEntries(year, month);
  }

  // Create a new entry
  async function handleCreate(data: TimesheetCreate | TimesheetUpdate) {
    setIsSaving(true);
    try {
      await api.post<TimesheetEntry>("/timesheets", data);
      setShowForm(false);
      if (viewMode === "calendar") {
        await fetchMonthEntries(selectedDate.getFullYear(), selectedDate.getMonth());
      } else {
        setPage(1);
        await fetchEntries();
      }
    } catch (err) {
      if (err instanceof ApiRequestError && err.errors) {
        throw new Error(err.errors.map((e) => `${e.field}: ${e.message}`).join(", "));
      }
      throw err;
    } finally {
      setIsSaving(false);
    }
  }

  // Add entry for selected date (calendar view)
  async function handleAddForDate(data: TimesheetCreate) {
    setIsSaving(true);
    try {
      await api.post<TimesheetEntry>("/timesheets", data);
      await fetchMonthEntries(selectedDate.getFullYear(), selectedDate.getMonth());
    } catch (err) {
      if (err instanceof ApiRequestError && err.errors) {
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
      if (viewMode === "calendar") {
        await fetchMonthEntries(selectedDate.getFullYear(), selectedDate.getMonth());
      } else {
        await fetchEntries();
      }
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

  // Update entry by ID (for calendar view)
  async function handleUpdateEntry(entryId: string, data: TimesheetUpdate) {
    setIsSaving(true);
    try {
      await api.put<TimesheetEntry>(`/timesheets/${entryId}`, data);
      await fetchMonthEntries(selectedDate.getFullYear(), selectedDate.getMonth());
    } catch (err) {
      if (err instanceof ApiRequestError) {
        if (err.status === 409) {
          alert("This entry has been approved and cannot be modified.");
        } else if (err.status === 403) {
          alert("You do not have permission to edit this entry.");
        } else {
          alert(err.message || "Failed to update entry.");
        }
      }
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
      if (viewMode === "calendar") {
        await fetchMonthEntries(selectedDate.getFullYear(), selectedDate.getMonth());
      } else {
        await fetchEntries();
      }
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

  // Delete entry by ID (for calendar view)
  async function handleDeleteEntry(entryId: string) {
    try {
      await api.delete(`/timesheets/${entryId}`);
      await fetchMonthEntries(selectedDate.getFullYear(), selectedDate.getMonth());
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
    }
  }

  // Submit all draft entries for a day
  async function handleSubmitDay() {
    setIsSaving(true);
    try {
      const draftEntries = selectedDateEntries.filter((e) => e.status === "draft");
      for (const entry of draftEntries) {
        await api.put<TimesheetEntry>(`/timesheets/${entry.id}`, {
          ...entry,
          status: "submitted",
        });
      }
      await fetchMonthEntries(selectedDate.getFullYear(), selectedDate.getMonth());
    } catch (err) {
      console.error("Failed to submit entries:", err);
      alert("Failed to submit some entries. Please try again.");
    } finally {
      setIsSaving(false);
    }
  }

  function handleFilterChange(newFilters: Filters) {
    setFilters(newFilters);
    setPage(1);
  }

  function handleEdit(entry: TimesheetEntry) {
    setEditingEntry(entry);
    setShowForm(false);
  }

  function handleCancelEdit() {
    setEditingEntry(null);
  }

  return (
    <div className="space-y-6">
      {/* Page header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <h1 className="text-2xl font-bold text-gray-900">Time</h1>
        <div className="flex items-center gap-2">
          {/* View toggle */}
          <div className="flex items-center bg-gray-100 rounded-lg p-1">
            <button
              onClick={() => setViewMode("calendar")}
              className={`px-3 py-1.5 text-sm font-medium rounded-md transition-colors ${
                viewMode === "calendar"
                  ? "bg-white text-gray-900 shadow-sm"
                  : "text-gray-600 hover:text-gray-900"
              }`}
            >
              Weekly view
            </button>
            <button
              onClick={() => setViewMode("list")}
              className={`px-3 py-1.5 text-sm font-medium rounded-md transition-colors ${
                viewMode === "list"
                  ? "bg-white text-gray-900 shadow-sm"
                  : "text-gray-600 hover:text-gray-900"
              }`}
            >
              Daily view
            </button>
          </div>
          {viewMode === "list" && !showForm && !editingEntry && (
            <Button onClick={() => setShowForm(true)}>Add Entry</Button>
          )}
        </div>
      </div>

      {viewMode === "calendar" ? (
        /* Calendar View */
        <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
          {/* Calendar */}
          <div className="xl:col-span-2">
            <CalendarView
              selectedDate={selectedDate}
              onDateSelect={setSelectedDate}
              entriesByDate={entriesByDate}
              onMonthChange={handleMonthChange}
            />
          </div>

          {/* Day Entries Panel */}
          <div className="xl:col-span-1">
            <DayEntriesPanel
              selectedDate={selectedDate}
              entries={selectedDateEntries}
              totalHours={selectedDateTotalHours}
              onAddEntry={handleAddForDate}
              onUpdateEntry={handleUpdateEntry}
              onDeleteEntry={handleDeleteEntry}
              onSubmitDay={handleSubmitDay}
              isLoading={isLoadingMonth}
              isSaving={isSaving}
            />
          </div>
        </div>
      ) : (
        /* List View */
        <>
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
        </>
      )}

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
