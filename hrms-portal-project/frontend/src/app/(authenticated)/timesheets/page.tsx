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
  const [addFormOpen, setAddFormOpen] = useState(false);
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

  // (Deletes for both views route through the confirmation dialog →
  //  handleDeleteConfirm below, so per-view direct-delete handlers are unused.)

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
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h1 className="text-[24px] font-bold text-[var(--text-primary)]">Timesheets</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Log, review and submit your work hours
          </p>
        </div>
        <div className="flex items-center gap-3">
          {/* + Log time — opens the existing add-entry form for the selected day */}
          <button onClick={() => setAddFormOpen(true)} className="ds-btn-primary">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="h-4 w-4">
              <path d="M12 5v14M5 12h14" strokeLinecap="round" />
            </svg>
            Log time
          </button>

          {/* Segmented control: Calendar / Daily (neutral, not navy) */}
          <div
            className="flex items-center rounded-full p-1"
            style={{ background: "#EEF0F5", border: "1px solid var(--border)" }}
          >
            {(["weekly", "daily"] as const).map((mode) => {
              const active = viewMode === mode;
              return (
                <button
                  key={mode}
                  onClick={() => setViewMode(mode)}
                  className="rounded-full px-4 py-1.5 text-sm font-medium transition-all"
                  style={{
                    background: active ? "var(--surface)" : "transparent",
                    color: active ? "var(--text-primary)" : "var(--text-secondary)",
                    boxShadow: active ? "var(--card-shadow)" : "none",
                  }}
                >
                  {mode === "weekly" ? "Calendar" : "Daily"}
                </button>
              );
            })}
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
              onDeleteEntry={async (id) => {
                const target = selectedDateEntries.find((e) => e.id === id);
                if (target) setDeleteTarget(target);
              }}
              onSubmitDay={handleSubmitDay}
              isLoading={isLoadingMonth}
              isSaving={isSaving}
              addFormOpen={addFormOpen}
              onAddFormOpenChange={setAddFormOpen}
            />
          </div>
        </div>
      ) : (
        /* Daily View - Today only */
        <div className="ds-card p-5">
          <DailyEntryView
            entries={todayEntries}
            totalHours={todayTotalHours}
            onAddEntry={handleAddForToday}
            onUpdateEntry={handleUpdateTodayEntry}
            onDeleteEntry={async (id) => {
              const target = todayEntries.find((e) => e.id === id);
              if (target) setDeleteTarget(target);
            }}
            onSubmitTimesheet={handleSubmitToday}
            isLoading={isLoadingToday}
            isSaving={isSaving}
            addFormOpen={addFormOpen}
            onAddFormOpenChange={setAddFormOpen}
          />
        </div>
      )}

      {/* Delete Confirmation Dialog */}
      <ConfirmDialog
        open={!!deleteTarget}
        title="Delete time entry?"
        message={
          deleteTarget
            ? `${deleteTarget.jira_ref || "Entry"} · ${Number(deleteTarget.hours).toFixed(2)}h on ${new Date(
                deleteTarget.entry_date + "T00:00:00"
              ).toLocaleDateString("en-US", { month: "short", day: "numeric" })}`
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
