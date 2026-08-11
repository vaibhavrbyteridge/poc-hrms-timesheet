"use client";

import { useCallback } from "react";
import { api } from "@/lib/api";
import type { JiraTicket } from "@/lib/types";
import { DashboardSection } from "./DashboardSection";

/**
 * Dashboard section showing assigned Jira tasks.
 * Uses GET /api/jira/tickets endpoint.
 */
export function JiraTasks() {
  const fetchJiraTasks = useCallback(async (): Promise<JiraTicket[]> => {
    const result = await api.get<JiraTicket[]>("/jira/tickets");
    return result;
  }, []);

  return (
    <DashboardSection<JiraTicket[]>
      title="Jira Tasks"
      fetchData={fetchJiraTasks}
      renderEmpty={() => (
        <p className="text-gray-500 text-sm">No assigned tasks found.</p>
      )}
      renderContent={(tickets) => {
        if (tickets.length === 0) {
          return (
            <p className="text-gray-500 text-sm">No assigned tasks found.</p>
          );
        }
        return (
          <ul className="divide-y divide-gray-100" aria-label="Assigned Jira tasks">
            {tickets.map((ticket) => (
              <li key={ticket.ticket_id} className="py-3 first:pt-0 last:pb-0">
                <div className="flex items-start justify-between">
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-medium text-gray-900">
                      {ticket.ticket_id}
                    </p>
                    <p className="text-sm text-gray-600 truncate">
                      {ticket.summary}
                    </p>
                  </div>
                  <span className="ml-2 inline-flex items-center rounded-md bg-green-50 px-2 py-1 text-xs font-medium text-green-700">
                    {ticket.status}
                  </span>
                </div>
                {ticket.sprint_name && (
                  <p className="mt-1 text-xs text-gray-400">
                    Sprint: {ticket.sprint_name}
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
