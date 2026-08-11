"use client";

import { useCallback } from "react";
import { api } from "@/lib/api";
import type { PaginatedResult, TimesheetEntry } from "@/lib/types";
import { DashboardSection } from "./DashboardSection";

/**
 * Get the Monday and Sunday of the current week.
 */
function getCurrentWeekRange(): { start: string; end: string } {
  const now = new Date();
  const dayOfWeek = now.getDay(); // 0 = Sunday, 1 = Monday, ...
  const diffToMonday = dayOfWeek === 0 ? -6 : 1 - dayOfWeek;

  const monday = new Date(now);
  monday.setDate(now.getDate() + diffToMonday);

  const sunday = new Date(monday);
  sunday.setDate(monday.getDate() + 6);

  return {
    start: monday.toISOString().split("T")[0],
    end: sunday.toISOString().split("T")[0],
  };
}

interface WeeklyData {
  totalHours: number;
  dailyHours: { day: string; hours: number }[];
}

const DAY_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

/**
 * Dashboard section showing weekly hours summary (Mon-Sun).
 */
export function WeeklySummary() {
  const fetchWeeklyData = useCallback(async (): Promise<WeeklyData> => {
    const { start, end } = getCurrentWeekRange();
    const result = await api.get<PaginatedResult<TimesheetEntry>>(
      `/timesheets?start_date=${start}&end_date=${end}&page_size=50`
    );

    // Calculate daily hours from entries
    const dailyMap = new Map<string, number>();
    const monday = new Date(start + "T00:00:00");

    for (let i = 0; i < 7; i++) {
      const d = new Date(monday);
      d.setDate(monday.getDate() + i);
      dailyMap.set(d.toISOString().split("T")[0], 0);
    }

    let totalHours = 0;
    for (const entry of result.items) {
      const existing = dailyMap.get(entry.entry_date) || 0;
      dailyMap.set(entry.entry_date, existing + entry.hours);
      totalHours += entry.hours;
    }

    const dailyHours = Array.from(dailyMap.entries()).map(
      ([date, hours], index) => ({
        day: DAY_LABELS[index],
        hours,
      })
    );

    return { totalHours, dailyHours };
  }, []);

  return (
    <DashboardSection<WeeklyData>
      title="Weekly Summary"
      fetchData={fetchWeeklyData}
      renderEmpty={() => (
        <p className="text-gray-500 text-sm">Hours logged this week: 0.00</p>
      )}
      renderContent={(data) => (
        <div className="space-y-4">
          <p className="text-2xl font-bold text-gray-900">
            {data.totalHours.toFixed(2)}{" "}
            <span className="text-sm font-normal text-gray-500">
              hours this week
            </span>
          </p>
          <div className="flex items-end gap-1" aria-label="Daily hours chart">
            {data.dailyHours.map(({ day, hours }) => (
              <div key={day} className="flex flex-col items-center flex-1">
                <div
                  className="w-full bg-primary-100 rounded-t"
                  style={{
                    height: `${Math.max(hours > 0 ? (hours / 10) * 60 : 2, 2)}px`,
                    backgroundColor:
                      hours > 0
                        ? "rgb(var(--color-primary-400, 99 102 241))"
                        : "rgb(229 231 235)",
                  }}
                  title={`${day}: ${hours.toFixed(2)}h`}
                  role="img"
                  aria-label={`${day}: ${hours.toFixed(2)} hours`}
                />
                <span className="text-xs text-gray-500 mt-1">{day}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    />
  );
}
