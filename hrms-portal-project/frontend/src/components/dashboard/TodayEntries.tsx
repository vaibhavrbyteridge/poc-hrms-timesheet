"use client";

import { useCallback } from "react";
import { api } from "@/lib/api";
import type { PaginatedResult, TimesheetEntry } from "@/lib/types";
import { DashboardSection } from "./DashboardSection";

function formatDate(dateStr: string): string {
  const date = new Date(dateStr + "T00:00:00");
  return date.toLocaleDateString(undefined, {
    weekday: "short",
    month: "short",
    day: "numeric",
  });
}

/**
 * Dashboard section showing today's timesheet entries.
 * Fetches entries filtered to today's date.
 */
export function TodayEntries() {
  const fetchTodayEntries = useCallback(async () => {
    const today = new Date().toISOString().split("T")[0];
    const result = await api.get<PaginatedResult<TimesheetEntry>>(
      `/timesheets?start_date=${today}&end_date=${today}`
    );
    return result.items;
  }, []);

  return (
    <DashboardSection<TimesheetEntry[]>
      title="Today's Entries"
      fetchData={fetchTodayEntries}
      renderEmpty={() => (
        <p className="text-gray-500 text-sm">
          No timesheet entries for today yet.
        </p>
      )}
      renderContent={(entries) => {
        if (entries.length === 0) {
          return (
            <p className="text-gray-500 text-sm">
              No timesheet entries for today yet.
            </p>
          );
        }
        return (
          <ul className="divide-y divide-gray-100" aria-label="Today's timesheet entries">
            {entries.map((entry) => (
              <li key={entry.id} className="py-3 first:pt-0 last:pb-0">
                <div className="flex items-start justify-between">
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-medium text-gray-900 truncate">
                      {entry.jira_ref}
                    </p>
                    <p className="text-sm text-gray-600 truncate">
                      {entry.description}
                    </p>
                  </div>
                  <span className="ml-2 inline-flex items-center rounded-md bg-blue-50 px-2 py-1 text-xs font-medium text-blue-700">
                    {entry.hours}h
                  </span>
                </div>
              </li>
            ))}
          </ul>
        );
      }}
    />
  );
}
