"use client";

import { useCallback } from "react";
import { api } from "@/lib/api";
import type { CalendarEvent } from "@/lib/types";
import { DashboardSection } from "./DashboardSection";

function formatEventTime(isoStr: string): string {
  const date = new Date(isoStr);
  return date.toLocaleString(undefined, {
    weekday: "short",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatDuration(start: string, end: string): string {
  const startDate = new Date(start);
  const endDate = new Date(end);
  const diffMs = endDate.getTime() - startDate.getTime();
  const diffMin = Math.round(diffMs / 60000);

  if (diffMin < 60) {
    return `${diffMin}m`;
  }
  const hours = Math.floor(diffMin / 60);
  const mins = diffMin % 60;
  return mins > 0 ? `${hours}h ${mins}m` : `${hours}h`;
}

/**
 * Dashboard section showing upcoming calendar events (next 7 days).
 * Uses GET /api/calendar/events endpoint.
 */
export function UpcomingEvents() {
  const fetchEvents = useCallback(async (): Promise<CalendarEvent[]> => {
    const today = new Date();
    const endDate = new Date(today);
    endDate.setDate(today.getDate() + 7);

    const startStr = today.toISOString().split("T")[0];
    const endStr = endDate.toISOString().split("T")[0];

    const result = await api.get<CalendarEvent[]>(
      `/calendar/events?start_date=${startStr}&end_date=${endStr}`
    );
    return result;
  }, []);

  return (
    <DashboardSection<CalendarEvent[]>
      title="Upcoming Events"
      fetchData={fetchEvents}
      renderEmpty={() => (
        <p className="text-gray-500 text-sm">
          No upcoming events in the next 7 days.
        </p>
      )}
      renderContent={(events) => {
        if (events.length === 0) {
          return (
            <p className="text-gray-500 text-sm">
              No upcoming events in the next 7 days.
            </p>
          );
        }
        return (
          <ul className="divide-y divide-gray-100" aria-label="Upcoming calendar events">
            {events.map((event, index) => (
              <li key={`${event.name}-${event.start_time}-${index}`} className="py-3 first:pt-0 last:pb-0">
                <div className="flex items-start justify-between">
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-medium text-gray-900 truncate">
                      {event.name}
                    </p>
                    <p className="text-xs text-gray-500">
                      {formatEventTime(event.start_time)}
                    </p>
                  </div>
                  <span className="ml-2 inline-flex items-center rounded-md bg-purple-50 px-2 py-1 text-xs font-medium text-purple-700">
                    {formatDuration(event.start_time, event.end_time)}
                  </span>
                </div>
                {event.attendees.length > 0 && (
                  <p className="mt-1 text-xs text-gray-400 truncate">
                    {event.attendees.length} attendee{event.attendees.length !== 1 ? "s" : ""}
                  </p>
                )}
              </li>
            ))}
          </ul>
        );
      }}
    />
  );
}
