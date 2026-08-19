"use client";

import { useState, useMemo } from "react";
import { Button } from "@/components/ui";

interface CalendarViewProps {
  selectedDate: Date;
  onDateSelect: (date: Date) => void;
  entriesByDate: Record<string, { totalHours: number; entryCount: number }>;
  onMonthChange?: (year: number, month: number) => void;
}

function getDaysInMonth(year: number, month: number): number {
  return new Date(year, month + 1, 0).getDate();
}

function getFirstDayOfMonth(year: number, month: number): number {
  // Returns 0 for Sunday, 1 for Monday, etc.
  const day = new Date(year, month, 1).getDay();
  // Convert to Monday = 0, Sunday = 6
  return day === 0 ? 6 : day - 1;
}

function formatDateKey(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

const MONTH_NAMES = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December"
];

const DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export function CalendarView({
  selectedDate,
  onDateSelect,
  entriesByDate,
  onMonthChange,
}: CalendarViewProps) {
  const [viewYear, setViewYear] = useState(selectedDate.getFullYear());
  const [viewMonth, setViewMonth] = useState(selectedDate.getMonth());

  const today = useMemo(() => new Date(), []);
  const todayKey = formatDateKey(today);

  const daysInMonth = getDaysInMonth(viewYear, viewMonth);
  const firstDayOffset = getFirstDayOfMonth(viewYear, viewMonth);

  // Calculate weeks for the calendar grid
  const weeks = useMemo(() => {
    const result: (number | null)[][] = [];
    let currentWeek: (number | null)[] = [];

    // Add empty cells for days before the first of the month
    for (let i = 0; i < firstDayOffset; i++) {
      currentWeek.push(null);
    }

    // Add days of the month
    for (let day = 1; day <= daysInMonth; day++) {
      currentWeek.push(day);
      if (currentWeek.length === 7) {
        result.push(currentWeek);
        currentWeek = [];
      }
    }

    // Fill remaining cells in the last week
    if (currentWeek.length > 0) {
      while (currentWeek.length < 7) {
        currentWeek.push(null);
      }
      result.push(currentWeek);
    }

    return result;
  }, [daysInMonth, firstDayOffset]);

  function handlePrevMonth() {
    let newMonth = viewMonth - 1;
    let newYear = viewYear;
    if (newMonth < 0) {
      newMonth = 11;
      newYear -= 1;
    }
    setViewMonth(newMonth);
    setViewYear(newYear);
    onMonthChange?.(newYear, newMonth);
  }

  function handleNextMonth() {
    let newMonth = viewMonth + 1;
    let newYear = viewYear;
    if (newMonth > 11) {
      newMonth = 0;
      newYear += 1;
    }
    setViewMonth(newMonth);
    setViewYear(newYear);
    onMonthChange?.(newYear, newMonth);
  }

  function handleGoToToday() {
    const now = new Date();
    setViewYear(now.getFullYear());
    setViewMonth(now.getMonth());
    onDateSelect(now);
    onMonthChange?.(now.getFullYear(), now.getMonth());
  }

  function handleDayClick(day: number) {
    const date = new Date(viewYear, viewMonth, day);
    onDateSelect(date);
  }

  function isWeekend(dayOfWeek: number): boolean {
    // In our grid: 5 = Saturday, 6 = Sunday
    return dayOfWeek === 5 || dayOfWeek === 6;
  }

  function isSelected(day: number): boolean {
    return (
      selectedDate.getFullYear() === viewYear &&
      selectedDate.getMonth() === viewMonth &&
      selectedDate.getDate() === day
    );
  }

  function isToday(day: number): boolean {
    const dateKey = `${viewYear}-${String(viewMonth + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
    return dateKey === todayKey;
  }

  function getDateEntry(day: number): { totalHours: number; entryCount: number } | undefined {
    const dateKey = `${viewYear}-${String(viewMonth + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
    return entriesByDate[dateKey];
  }

  function getHoursBadgeColor(hours: number): string {
    if (hours >= 8) return "bg-green-500 text-white";
    if (hours >= 6) return "bg-yellow-500 text-white";
    if (hours > 0) return "bg-orange-500 text-white";
    return "";
  }

  return (
    <div className="bg-white rounded-lg border border-gray-200 shadow-sm">
      {/* Header with month navigation */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200">
        <div className="flex items-center gap-3">
          <button
            onClick={handlePrevMonth}
            className="p-2 text-gray-600 hover:text-gray-900 hover:bg-gray-100 rounded-full transition-colors"
            aria-label="Previous month"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
            </svg>
          </button>
          <h2 className="text-lg font-semibold text-navy-900 min-w-[180px]">
            {MONTH_NAMES[viewMonth]}, {viewYear}
          </h2>
          <button
            onClick={handleNextMonth}
            className="p-2 text-gray-600 hover:text-gray-900 hover:bg-gray-100 rounded-full transition-colors"
            aria-label="Next month"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
            </svg>
          </button>
        </div>
        <div className="flex items-center gap-4">
          <Button variant="secondary" size="sm" onClick={handleGoToToday}>
            Current
          </Button>
          <div className="flex items-center gap-4 text-xs text-gray-500">
            <span className="flex items-center gap-1.5">
              <span className="w-3 h-3 rounded bg-gray-100 border border-gray-300"></span>
              Non-working days
            </span>
            <span className="flex items-center gap-1.5">
              <span className="w-3 h-3 rounded bg-primary-100 border border-primary-400"></span>
              Today
            </span>
          </div>
        </div>
      </div>

      {/* Calendar grid */}
      <div className="p-4">
        {/* Day headers */}
        <div className="grid grid-cols-7 mb-2 border-b border-gray-100 pb-2">
          {DAY_NAMES.map((name, idx) => (
            <div
              key={name}
              className={`text-center text-sm font-medium py-2 ${
                isWeekend(idx) ? "text-gray-400" : "text-gray-600"
              }`}
            >
              {name}
            </div>
          ))}
        </div>

        {/* Weeks */}
        <div className="space-y-1">
          {weeks.map((week, weekIdx) => (
            <div key={weekIdx} className="grid grid-cols-7 gap-1">
              {week.map((day, dayIdx) => {
                if (day === null) {
                  return (
                    <div
                      key={`empty-${dayIdx}`}
                      className="h-20 rounded-md bg-gray-50/50"
                    />
                  );
                }

                const entry = getDateEntry(day);
                const selected = isSelected(day);
                const todayFlag = isToday(day);
                const weekend = isWeekend(dayIdx);

                return (
                  <button
                    key={day}
                    onClick={() => handleDayClick(day)}
                    className={`
                      h-20 rounded-md border-2 text-left p-2 transition-all relative
                      hover:border-primary-400 hover:shadow-md
                      focus:outline-none focus:ring-2 focus:ring-primary-500 focus:ring-offset-1
                      ${selected ? "border-primary-600 bg-primary-50 shadow-sm" : "border-transparent"}
                      ${todayFlag && !selected ? "border-primary-300 bg-primary-50/50" : ""}
                      ${weekend ? "bg-gray-50" : "bg-white hover:bg-gray-50/50"}
                    `}
                    aria-label={`${MONTH_NAMES[viewMonth]} ${day}, ${viewYear}${entry ? `, ${entry.totalHours} hours logged` : ""}`}
                    aria-pressed={selected}
                  >
                    <div className="flex flex-col h-full">
                      <span
                        className={`text-sm font-medium ${
                          todayFlag
                            ? "text-primary-700 font-bold"
                            : weekend
                            ? "text-gray-400"
                            : "text-gray-700"
                        }`}
                      >
                        {day}
                      </span>
                      {entry && entry.totalHours > 0 && (
                        <div className="mt-auto">
                          <span
                            className={`inline-block px-2 py-0.5 rounded-full text-xs font-bold ${getHoursBadgeColor(
                              entry.totalHours
                            )}`}
                          >
                            {entry.totalHours}h
                          </span>
                        </div>
                      )}
                    </div>
                  </button>
                );
              })}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
