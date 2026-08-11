"use client";

import type { SuggestionCard as SuggestionCardType } from "@/lib/types";
import { Button } from "@/components/ui";

export interface SuggestionCardProps {
  suggestion: SuggestionCardType;
  onApprove: (suggestion: SuggestionCardType) => void;
  onReject: (suggestion: SuggestionCardType) => void;
  disabled?: boolean;
}

/**
 * Displays an AI-generated timesheet suggestion with approve/reject actions.
 * Shows project name, description, hours, and Jira reference.
 * Validates: Requirement 17.4
 */
export function SuggestionCard({
  suggestion,
  onApprove,
  onReject,
  disabled = false,
}: SuggestionCardProps) {
  return (
    <div
      className="border border-gray-200 rounded-lg p-3 bg-gray-50"
      role="article"
      aria-label={`Suggestion: ${suggestion.description}`}
    >
      <div className="space-y-1 mb-3">
        <div className="flex items-center justify-between">
          <span className="text-xs font-medium text-primary-700 uppercase tracking-wide">
            {suggestion.project_name}
          </span>
          <span className="text-xs text-gray-500 font-mono">
            {suggestion.jira_ref}
          </span>
        </div>
        <p className="text-sm text-gray-800">{suggestion.description}</p>
        <p className="text-xs text-gray-500">
          Duration: <span className="font-medium">{suggestion.hours}h</span>
        </p>
      </div>

      <div className="flex gap-2">
        <Button
          variant="primary"
          size="sm"
          onClick={() => onApprove(suggestion)}
          disabled={disabled}
          aria-label={`Approve suggestion: ${suggestion.description}`}
        >
          ✓ Approve
        </Button>
        <Button
          variant="secondary"
          size="sm"
          onClick={() => onReject(suggestion)}
          disabled={disabled}
          aria-label={`Reject suggestion: ${suggestion.description}`}
        >
          ✗ Reject
        </Button>
      </div>
    </div>
  );
}
