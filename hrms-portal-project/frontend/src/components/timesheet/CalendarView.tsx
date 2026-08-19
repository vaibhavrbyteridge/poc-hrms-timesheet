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

const DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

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

  function getHoursColor(hours: number): string {
    if (hours >= 8) return "bg-green-100 text-green-800";
    if (hours >= 4) return "bg-yellow-100 text-yellow-800";
    if (hours > 0) return "bg-orange-100 text-orange-800";
    return "";
  }

  return (
    <div className="bg-white rounded-lg border border-gray-200 shadow-sm">
      {/* Header with month navigation */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-gray-200">
        <div className="flex items-center gap-2">
          <Button variant="ghost" size="sm" onClick={handlePrevMonth} aria-label="Previous month">
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
            </svg>
          </Button>
          <h2 className="text-lg font-semibold text-primary-700 min-w-[160px] text-center">
            {MONTH_NAMES[viewMonth]}, {viewYear}
          </h2>
          <Button variant="ghost" size="sm" onClick={handleNextMonth} aria-label="Next month">
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
            </svg>
          </Button>
        </div>
        <div className="flex items-center gap-4">
          <Button variant="secondary" size="sm" onClick={handleGoToToday}>
            Current
          </Button>
          <div className="flex items-center gap-3 text-xs text-gray-600">
            <span className="flex items-center gap-1">
              <span className="w-3 h-3 rounded bg-gray-100 border border-gray-300"></span>
              Non-working days
            </span>
            <span className="flex items-center gap-1">
              <span className="w-3 h-3 rounded bg-primary-100 border border-primary-300"></span>
              Today
            </span>
          </div>
        </div>
      </div>

      {/* Calendar grid */}
      <div className="p-4">
        {/* Day headers */}
        <div className="grid grid-cols-7 mb-2">
          {DAY_NAMES.map((name, idx) => (
            <div
              key={name}
              className={`text-center text-sm font-medium py-2 ${
                isWeekend(idx) ? "text-gray-400" : "text-gray-700"
              }`}
            >
              {name.substring(0, 3)}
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
                      className="h-20 rounded-md bg-gray-50"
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
                      h-20 rounded-md border-2 text-left p-2 transition-all
                      hover:border-primary-400 hover:shadow-sm
                      focus:outline-none focus:ring-2 focus:ring-primary-500 focus:ring-offset-1
                      ${selected ? "border-primary-600 bg-primary-50" : "border-transparent"}
                      ${todayFlag && !selected ? "border-primary-300 bg-primary-50/50" : ""}
                      ${weekend ? "bg-gray-50" : "bg-white"}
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
                            className={`inline-block px-1.5 py-0.5 rounded text-xs font-medium ${getHoursColor(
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
