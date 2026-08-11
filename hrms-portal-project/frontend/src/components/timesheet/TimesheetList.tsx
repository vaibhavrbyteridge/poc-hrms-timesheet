"use client";

import type { TimesheetEntry } from "@/lib/types";
import { Button } from "@/components/ui";

interface TimesheetListProps {
  entries: TimesheetEntry[];
  page: number;
  totalPages: number;
  total: number;
  onPageChange: (page: number) => void;
  onEdit: (entry: TimesheetEntry) => void;
  onDelete: (entry: TimesheetEntry) => void;
  isLoading?: boolean;
}

function formatDate(dateStr: string): string {
  const date = new Date(dateStr + "T00:00:00");
  return date.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

function getStatusBadgeClasses(status: string): string {
  switch (status) {
    case "approved":
      return "bg-green-100 text-green-800";
    case "submitted":
      return "bg-blue-100 text-blue-800";
    default:
      return "bg-gray-100 text-gray-800";
  }
}

function getSourceBadgeClasses(source: string): string {
  switch (source) {
    case "ai_suggested":
      return "bg-purple-100 text-purple-800";
    case "teams":
      return "bg-indigo-100 text-indigo-800";
    default:
      return "bg-gray-100 text-gray-600";
  }
}

export function TimesheetList({
  entries,
  page,
  totalPages,
  total,
  onPageChange,
  onEdit,
  onDelete,
  isLoading = false,
}: TimesheetListProps) {
  if (isLoading) {
    return (
      <div className="py-12 text-center">
        <div className="animate-pulse text-gray-600">Loading entries...</div>
      </div>
    );
  }

  if (entries.length === 0) {
    return (
      <div className="py-12 text-center">
        <p className="text-gray-700 text-sm">No timesheet entries found.</p>
      </div>
    );
  }

  return (
    <div>
      {/* Desktop table view */}
      <div className="hidden md:block overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-gray-200">
              <th className="text-left py-3 px-3 font-medium text-gray-600">Date</th>
              <th className="text-left py-3 px-3 font-medium text-gray-600">Jira Ref</th>
              <th className="text-left py-3 px-3 font-medium text-gray-600">Description</th>
              <th className="text-right py-3 px-3 font-medium text-gray-600">Hours</th>
              <th className="text-center py-3 px-3 font-medium text-gray-600">Status</th>
              <th className="text-center py-3 px-3 font-medium text-gray-600">Source</th>
              <th className="text-right py-3 px-3 font-medium text-gray-600">Actions</th>
            </tr>
          </thead>
          <tbody>
            {entries.map((entry) => (
              <tr key={entry.id} className="border-b border-gray-100 hover:bg-gray-50">
                <td className="py-3 px-3 whitespace-nowrap">{formatDate(entry.entry_date)}</td>
                <td className="py-3 px-3 whitespace-nowrap font-mono text-xs">{entry.jira_ref}</td>
                <td className="py-3 px-3 max-w-xs truncate" title={entry.description}>
                  {entry.description}
                </td>
                <td className="py-3 px-3 text-right whitespace-nowrap">{entry.hours}h</td>
                <td className="py-3 px-3 text-center">
                  <span className={`inline-block px-2 py-0.5 rounded-full text-xs font-medium ${getStatusBadgeClasses(entry.status)}`}>
                    {entry.status}
                  </span>
                </td>
                <td className="py-3 px-3 text-center">
                  <span className={`inline-block px-2 py-0.5 rounded-full text-xs font-medium ${getSourceBadgeClasses(entry.source)}`}>
                    {entry.source === "ai_suggested" ? "AI" : entry.source}
                  </span>
                </td>
                <td className="py-3 px-3 text-right whitespace-nowrap">
                  <div className="flex items-center justify-end gap-1">
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => onEdit(entry)}
                      disabled={entry.status === "approved"}
                      aria-label={`Edit entry ${entry.jira_ref}`}
                    >
                      Edit
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => onDelete(entry)}
                      disabled={entry.status === "approved"}
                      aria-label={`Delete entry ${entry.jira_ref}`}
                      className="text-red-600 hover:text-red-700 hover:bg-red-50"
                    >
                      Delete
                    </Button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Mobile card view */}
      <div className="md:hidden space-y-3">
        {entries.map((entry) => (
          <div key={entry.id} className="border border-gray-200 rounded-lg p-4 space-y-2">
            <div className="flex items-center justify-between">
              <span className="font-mono text-xs font-medium">{entry.jira_ref}</span>
              <span className={`inline-block px-2 py-0.5 rounded-full text-xs font-medium ${getStatusBadgeClasses(entry.status)}`}>
                {entry.status}
              </span>
            </div>
            <p className="text-sm text-gray-700 line-clamp-2">{entry.description}</p>
            <div className="flex items-center justify-between text-xs text-gray-700">
              <span>{formatDate(entry.entry_date)}</span>
              <span className="font-medium">{entry.hours}h</span>
            </div>
            <div className="flex items-center gap-2 pt-1">
              <Button
                variant="secondary"
                size="sm"
                onClick={() => onEdit(entry)}
                disabled={entry.status === "approved"}
                aria-label={`Edit entry ${entry.jira_ref}`}
              >
                Edit
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => onDelete(entry)}
                disabled={entry.status === "approved"}
                aria-label={`Delete entry ${entry.jira_ref}`}
                className="text-red-600 hover:text-red-700"
              >
                Delete
              </Button>
            </div>
          </div>
        ))}
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between pt-4 border-t border-gray-200 mt-4">
          <p className="text-sm text-gray-600">
            Showing page {page} of {totalPages} ({total} entries)
          </p>
          <div className="flex items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => onPageChange(page - 1)}
              disabled={page <= 1}
              aria-label="Previous page"
            >
              Previous
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => onPageChange(page + 1)}
              disabled={page >= totalPages}
              aria-label="Next page"
            >
              Next
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
