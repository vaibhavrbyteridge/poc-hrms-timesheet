"use client";

import { useState, useMemo } from "react";
import { StatusPill } from "@/components/shell/ui";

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
  const day = new Date(year, month, 1).getDay();
  return day === 0 ? 6 : day - 1; // Monday = 0
}

const MONTH_NAMES = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];
const DAY_NAMES = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"];

const ChevronLeft = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="h-5 w-5">
    <path d="M15 19l-7-7 7-7" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);
const ChevronRight = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="h-5 w-5">
    <path d="M9 5l7 7-7 7" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);
export function CalendarView({
  selectedDate,
  onDateSelect,
  entriesByDate,
  onMonthChange,
}: CalendarViewProps) {
  const [viewYear, setViewYear] = useState(selectedDate.getFullYear());
  const [viewMonth, setViewMonth] = useState(selectedDate.getMonth());

  const today = useMemo(() => new Date(), []);
  const todayKey = keyOf(today.getFullYear(), today.getMonth() + 1, today.getDate());

  const daysInMonth = getDaysInMonth(viewYear, viewMonth);
  const firstDayOffset = getFirstDayOfMonth(viewYear, viewMonth);

  const weeks = useMemo(() => {
    const result: (number | null)[][] = [];
    let week: (number | null)[] = [];
    for (let i = 0; i < firstDayOffset; i++) week.push(null);
    for (let d = 1; d <= daysInMonth; d++) {
      week.push(d);
      if (week.length === 7) {
        result.push(week);
        week = [];
      }
    }
    if (week.length > 0) {
      while (week.length < 7) week.push(null);
      result.push(week);
    }
    return result;
  }, [daysInMonth, firstDayOffset]);

  function keyOfDay(day: number) {
    return keyOf(viewYear, viewMonth + 1, day);
  }

  function changeMonth(delta: number) {
    let m = viewMonth + delta;
    let y = viewYear;
    if (m < 0) { m = 11; y -= 1; }
    if (m > 11) { m = 0; y += 1; }
    setViewMonth(m);
    setViewYear(y);
    onMonthChange?.(y, m);
  }

  function goToToday() {
    const now = new Date();
    setViewYear(now.getFullYear());
    setViewMonth(now.getMonth());
    onDateSelect(now);
    onMonthChange?.(now.getFullYear(), now.getMonth());
  }

  const isWeekend = (dayIdx: number) => dayIdx === 5 || dayIdx === 6;
  const isSelected = (day: number) =>
    selectedDate.getFullYear() === viewYear &&
    selectedDate.getMonth() === viewMonth &&
    selectedDate.getDate() === day;
  const isToday = (day: number) => keyOfDay(day) === todayKey;

  function hoursTone(h: number): "success" | "warning" | "neutral" | null {
    if (h >= 8) return "success";
    if (h >= 6) return "warning";
    if (h > 0) return "neutral";
    return null;
  }

  return (
    <section className="ds-card">
      {/* Header */}
      <div className="flex items-center justify-between px-5 py-4 border-b" style={{ borderColor: "var(--border)" }}>
        <div className="flex items-center gap-2">
          <button
            onClick={() => changeMonth(-1)}
            className="flex h-8 w-8 items-center justify-center rounded-md text-[var(--text-secondary)] hover:bg-[var(--page-bg)] hover:text-[var(--text-primary)] transition-colors"
            aria-label="Previous month"
          >
            {ChevronLeft}
          </button>
          <h2 className="min-w-[150px] text-center text-[18px] font-semibold text-[var(--text-primary)]">
            {MONTH_NAMES[viewMonth]}, {viewYear}
          </h2>
          <button
            onClick={() => changeMonth(1)}
            className="flex h-8 w-8 items-center justify-center rounded-md text-[var(--text-secondary)] hover:bg-[var(--page-bg)] hover:text-[var(--text-primary)] transition-colors"
            aria-label="Next month"
          >
            {ChevronRight}
          </button>
        </div>
        <button onClick={goToToday} className="ds-btn-outline h-8 text-xs">
          Today
        </button>
      </div>

      {/* Legend */}
      <div className="flex items-center gap-4 px-5 pt-3 text-[11px] text-[var(--text-secondary)]">
        <LegendDot label="Today" ring />
        <LegendDot label="Selected" fill="var(--accent-500)" />
        <LegendDot label="Non-working day" fill="#D9DEE9" />
      </div>

      {/* Grid */}
      <div className="p-4 pt-3">
        <div className="grid grid-cols-7 border-b pb-2 mb-1" style={{ borderColor: "var(--border)" }}>
          {DAY_NAMES.map((name, idx) => (
            <div
              key={name}
              className="text-center text-[11px] font-medium uppercase tracking-wide py-1"
              style={{ color: isWeekend(idx) ? "#A6AEC0" : "var(--text-secondary)" }}
            >
              {name}
            </div>
          ))}
        </div>

        <div className="space-y-1">
          {weeks.map((week, wi) => (
            <div key={wi} className="grid grid-cols-7 gap-1">
              {week.map((day, di) => {
                if (day === null) {
                  return <div key={`e-${di}`} className="h-[88px] rounded-md" style={{ background: "var(--page-bg)" }} />;
                }
                const entry = entriesByDate[keyOfDay(day)];
                const selected = isSelected(day);
                const todayFlag = isToday(day);
                const weekend = isWeekend(di);
                const tone = entry ? hoursTone(entry.totalHours) : null;

                const style: React.CSSProperties = {};
                if (selected) {
                  style.background = "var(--accent-50)";
                } else if (weekend) {
                  style.background = "var(--page-bg)";
                } else {
                  style.background = "var(--surface)";
                }
                if (todayFlag) {
                  style.boxShadow = "inset 0 0 0 1.5px var(--accent-500)";
                }

                return (
                  <button
                    key={day}
                    onClick={() => onDateSelect(new Date(viewYear, viewMonth, day))}
                    className="h-[88px] rounded-md border p-2 text-left transition-colors hover:bg-[var(--accent-50)] focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-500)]"
                    style={{ ...style, borderColor: selected ? "var(--accent-500)" : "var(--border)" }}
                    aria-pressed={selected}
                    aria-label={`${MONTH_NAMES[viewMonth]} ${day}, ${viewYear}${entry ? `, ${entry.totalHours} hours` : ""}`}
                  >
                    <div className="flex h-full flex-col">
                      <span
                        className="text-sm font-medium tabular-nums"
                        style={{
                          color: selected
                            ? "var(--accent-600)"
                            : todayFlag
                            ? "var(--accent-500)"
                            : weekend
                            ? "#A6AEC0"
                            : "var(--text-primary)",
                          fontWeight: todayFlag ? 700 : 500,
                        }}
                      >
                        {day}
                      </span>
                      {tone && entry && (
                        <div className="mt-auto">
                          <StatusPill tone={tone}>{entry.totalHours}h</StatusPill>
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
    </section>
  );
}

function keyOf(y: number, m: number, d: number) {
  return `${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
}

function LegendDot({ label, fill, ring }: { label: string; fill?: string; ring?: boolean }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span
        className="inline-block h-2.5 w-2.5 rounded-full"
        style={
          ring
            ? { boxShadow: "inset 0 0 0 1.5px var(--accent-500)" }
            : { background: fill }
        }
      />
      {label}
    </span>
  );
}
