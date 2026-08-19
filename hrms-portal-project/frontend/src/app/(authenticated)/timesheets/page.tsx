"use client";

import { useState, useEffect, useCallback, useMemo } from "react";
import { Button } from "@/components/ui";
import {
  CalendarView,
  DailyEntryView,
  DayEntriesPanel,
  ConfirmDialog,
} from "@/components/timesheet";
import { api, ApiRequestError } from "@/lib/api";
import type {
  TimesheetEntry,
  TimesheetCreate,
  TimesheetUpdate,
  PaginatedResult,
} from "@/lib/types";

type ViewMode = "weekly" | "daily";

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

function getTodayDateString(): string {
  return new Date().toISOString().split("T")[0];
}

export default function TimesheetsPage() {
  const [viewMode, setViewMode] = useState<ViewMode>("weekly");
  const [selectedDate, setSelectedDate] = useState(new Date());
  const [monthEntries, setMonthEntries] = useState<TimesheetEntry[]>([]);
  const [todayEntries, setTodayEntries] = useState<TimesheetEntry[]>([]);
  const [isLoadingMonth, setIsLoadingMonth] = useState(false);
  const [isLoadingToday, setIsLoadingToday] = useState(false);
  const [isSaving, setIsSaving] = useState(false);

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

  // Get entries for selected date (weekly view)
  const selectedDateKey = formatDateKey(selectedDate);
  const selectedDateEntries = useMemo(() => {
    return monthEntries.filter((e) => e.entry_date === selectedDateKey);
  }, [monthEntries, selectedDateKey]);

  const selectedDateTotalHours = useMemo(() => {
    return selectedDateEntries.reduce((sum, e) => sum + Number(e.hours), 0);
  }, [selectedDateEntries]);

  // Calculate today's total hours (daily view)
  const todayTotalHours = useMemo(() => {
    return todayEntries.reduce((sum, e) => sum + Number(e.hours), 0);
  }, [todayEntries]);

  // Fetch entries for a month range (for weekly/calendar view)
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

  // Fetch today's entries (for daily view)
  const fetchTodayEntries = useCallback(async () => {
    setIsLoadingToday(true);
    try {
      const today = getTodayDateString();
      const params = new URLSearchParams();
      params.set("page", "1");
      params.set("page_size", "50");
      params.set("start_date", today);
      params.set("end_date", today);

      const result = await api.get<PaginatedResult<TimesheetEntry>>(
        `/timesheets?${params.toString()}`
      );
      setTodayEntries(result.items);
    } catch (err) {
      console.error("Failed to fetch today's entries:", err);
      setTodayEntries([]);
    } finally {
      setIsLoadingToday(false);
    }
  }, []);

  // Initial load and view mode change
  useEffect(() => {
    if (viewMode === "weekly") {
      fetchMonthEntries(selectedDate.getFullYear(), selectedDate.getMonth());
    } else {
      fetchTodayEntries();
    }
  }, [viewMode, fetchMonthEntries, fetchTodayEntries, selectedDate]);

  function handleMonthChange(year: number, month: number) {
    fetchMonthEntries(year, month);
  }

  // Add entry for selected date (weekly view)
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

  // Add entry for today (daily view)
  async function handleAddForToday(data: TimesheetCreate) {
    setIsSaving(true);
    try {
      await api.post<TimesheetEntry>("/timesheets", data);
      await fetchTodayEntries();
    } catch (err) {
      if (err instanceof ApiRequestError && err.errors) {
        throw new Error(err.errors.map((e) => `${e.field}: ${e.message}`).join(", "));
      }
      throw err;
    } finally {
      setIsSaving(false);
    }
  }

  // Update entry by ID (for weekly view)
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

  // Update entry for today (daily view)
  async function handleUpdateTodayEntry(entryId: string, data: TimesheetUpdate) {
    setIsSaving(true);
    try {
      await api.put<TimesheetEntry>(`/timesheets/${entryId}`, data);
      await fetchTodayEntries();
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

  // Delete entry by ID (for weekly view)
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

  // Delete entry for today (daily view)
  async function handleDeleteTodayEntry(entryId: string) {
    try {
      await api.delete(`/timesheets/${entryId}`);
      await fetchTodayEntries();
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

  // Submit all draft entries for a day (weekly view)
  async function handleSubmitDay() {
    setIsSaving(true);
    try {
      const draftEntries = selectedDateEntries.filter((e) => e.status === "draft");
      for (const entry of draftEntries) {
        await api.put<TimesheetEntry>(`/timesheets/${entry.id}`, {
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

  // Submit all draft entries for today (daily view)
  async function handleSubmitToday() {
    setIsSaving(true);
    try {
      const draftEntries = todayEntries.filter((e) => e.status === "draft");
      for (const entry of draftEntries) {
        await api.put<TimesheetEntry>(`/timesheets/${entry.id}`, {
          status: "submitted",
        });
      }
      await fetchTodayEntries();
    } catch (err) {
      console.error("Failed to submit entries:", err);
      alert("Failed to submit some entries. Please try again.");
    } finally {
      setIsSaving(false);
    }
  }

  // Delete confirmation handler
  async function handleDeleteConfirm() {
    if (!deleteTarget) return;
    setIsDeleting(true);
    try {
      await api.delete(`/timesheets/${deleteTarget.id}`);
      setDeleteTarget(null);
      if (viewMode === "weekly") {
        await fetchMonthEntries(selectedDate.getFullYear(), selectedDate.getMonth());
      } else {
        await fetchTodayEntries();
      }
    } catch (err) {
      if (err instanceof ApiRequestError) {
        alert(err.message || "Failed to delete entry.");
      }
      setDeleteTarget(null);
    } finally {
      setIsDeleting(false);
    }
  }

  return (
    <div className="space-y-6">
      {/* Page header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <h1 className="text-2xl font-bold text-navy-900">Time</h1>
        <div className="flex items-center gap-2">
          {/* View toggle */}
          <div className="flex items-center bg-white border border-gray-200 rounded-lg p-1 shadow-sm">
            <button
              onClick={() => setViewMode("weekly")}
              className={`px-4 py-2 text-sm font-medium rounded-md transition-all ${
                viewMode === "weekly"
                  ? "bg-navy-900 text-white shadow-sm"
                  : "text-gray-600 hover:text-gray-900 hover:bg-gray-50"
              }`}
            >
              Weekly view
            </button>
            <button
              onClick={() => setViewMode("daily")}
              className={`px-4 py-2 text-sm font-medium rounded-md transition-all ${
                viewMode === "daily"
                  ? "bg-navy-900 text-white shadow-sm"
                  : "text-gray-600 hover:text-gray-900 hover:bg-gray-50"
              }`}
            >
              Daily view
            </button>
          </div>
        </div>
      </div>

      {viewMode === "weekly" ? (
        /* Weekly/Calendar View */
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
        /* Daily View - Today only with table format */
        <div className="bg-white rounded-lg border border-gray-200 shadow-sm p-6">
          <DailyEntryView
            entries={todayEntries}
            totalHours={todayTotalHours}
            onAddEntry={handleAddForToday}
            onUpdateEntry={handleUpdateTodayEntry}
            onDeleteEntry={handleDeleteTodayEntry}
            onSubmitTimesheet={handleSubmitToday}
            isLoading={isLoadingToday}
            isSaving={isSaving}
          />
        </div>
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
        onConfirm={handleDeleteConfirm}
        onCancel={() => setDeleteTarget(null)}
        isLoading={isDeleting}
      />
    </div>
  );
}
