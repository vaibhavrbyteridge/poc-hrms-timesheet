"use client";

import { useState, type FormEvent } from "react";
import { Input } from "@/components/ui";
import type { TimesheetCreate, TimesheetEntry, TimesheetUpdate } from "@/lib/types";

interface ValidationErrors {
  entry_date?: string;
  jira_ref?: string;
  description?: string;
  hours?: string;
}

interface TimesheetFormProps {
  /** If provided, form is in edit mode */
  entry?: TimesheetEntry;
  onSubmit: (data: TimesheetCreate | TimesheetUpdate) => Promise<void>;
  onCancel?: () => void;
  isLoading?: boolean;
}

const JIRA_REF_REGEX = /^[A-Z]{2,10}-\d{1,5}$/;

function getTodayString(): string {
  return new Date().toISOString().split("T")[0];
}

function getMinDateString(): string {
  // Allow entries from the beginning of the current year or 365 days back, whichever is earlier
  const d = new Date();
  const yearStart = new Date(d.getFullYear(), 0, 1);
  const daysAgo = new Date();
  daysAgo.setDate(daysAgo.getDate() - 365);
  const minDate = yearStart < daysAgo ? yearStart : daysAgo;
  return minDate.toISOString().split("T")[0];
}

function validateFields(fields: {
  entry_date: string;
  jira_ref: string;
  description: string;
  hours: string;
}): ValidationErrors {
  const errors: ValidationErrors = {};

  // Validate entry_date
  if (!fields.entry_date) {
    errors.entry_date = "Date is required";
  } else {
    const date = new Date(fields.entry_date);
    const today = new Date(getTodayString());
    const minDate = new Date(getMinDateString());
    if (isNaN(date.getTime())) {
      errors.entry_date = "Invalid date";
    } else if (date > today) {
      errors.entry_date = "Date cannot be in the future";
    } else if (date < minDate) {
      errors.entry_date = "Date cannot be more than 1 year in the past";
    }
  }

  // Validate jira_ref
  if (!fields.jira_ref) {
    errors.jira_ref = "Jira reference is required";
  } else if (!JIRA_REF_REGEX.test(fields.jira_ref)) {
    errors.jira_ref = "Must be 2-10 uppercase letters, hyphen, 1-5 digits (e.g. DEV-123)";
  }

  // Validate description
  if (!fields.description) {
    errors.description = "Description is required";
  } else if (fields.description.length > 500) {
    errors.description = "Description must be 500 characters or less";
  }

  // Validate hours
  if (!fields.hours) {
    errors.hours = "Hours is required";
  } else {
    const hoursNum = parseFloat(fields.hours);
    if (isNaN(hoursNum)) {
      errors.hours = "Hours must be a number";
    } else if (hoursNum < 0.25) {
      errors.hours = "Minimum is 0.25 hours";
    } else if (hoursNum > 24) {
      errors.hours = "Maximum is 24 hours";
    } else {
      // Check max 2 decimal places
      const parts = fields.hours.split(".");
      if (parts[1] && parts[1].length > 2) {
        errors.hours = "Maximum 2 decimal places allowed";
      }
    }
  }

  return errors;
}

export function TimesheetForm({ entry, onSubmit, onCancel, isLoading = false }: TimesheetFormProps) {
  const isEditing = !!entry;

  const [entryDate, setEntryDate] = useState(entry?.entry_date || getTodayString());
  const [jiraRef, setJiraRef] = useState(entry?.jira_ref || "");
  const [description, setDescription] = useState(entry?.description || "");
  const [hours, setHours] = useState(entry ? String(entry.hours) : "");
  const [errors, setErrors] = useState<ValidationErrors>({});
  const [submitError, setSubmitError] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setSubmitError(null);

    const validationErrors = validateFields({ entry_date: entryDate, jira_ref: jiraRef, description, hours });
    setErrors(validationErrors);

    if (Object.keys(validationErrors).length > 0) {
      return;
    }

    const data = isEditing
      ? { entry_date: entryDate, jira_ref: jiraRef, description, hours: parseFloat(hours) }
      : { entry_date: entryDate, jira_ref: jiraRef, description, hours: parseFloat(hours), source: "web" as const };

    try {
      await onSubmit(data);
      // Reset form if creating (not editing)
      if (!isEditing) {
        setEntryDate(getTodayString());
        setJiraRef("");
        setDescription("");
        setHours("");
        setErrors({});
      }
    } catch (err) {
      if (err instanceof Error) {
        setSubmitError(err.message);
      } else {
        setSubmitError("An unexpected error occurred");
      }
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4" noValidate>
      {submitError && (
        <div className="p-3 rounded-md bg-red-50 border border-red-200" role="alert">
          <p className="text-sm text-red-700">{submitError}</p>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <Input
          label="Date"
          type="date"
          value={entryDate}
          onChange={(e) => setEntryDate(e.target.value)}
          min={getMinDateString()}
          max={getTodayString()}
          error={errors.entry_date}
          required
        />

        <Input
          label="Jira Reference"
          type="text"
          placeholder="SCRUM-123"
          value={jiraRef}
          onChange={(e) => setJiraRef(e.target.value.toUpperCase())}
          error={errors.jira_ref}
          className="font-mono uppercase"
          required
        />

        <div>
          <Input
            label="Hours"
            type="number"
            placeholder="1.5"
            step="0.25"
            min="0.25"
            max="24"
            value={hours}
            onChange={(e) => setHours(e.target.value)}
            error={errors.hours}
            required
          />
          {/* Quick-pick chips populate the existing hours field (no validation bypass). */}
          <div className="mt-2 flex flex-wrap gap-1.5">
            {["0.5", "1", "2", "4", "8"].map((h) => (
              <button
                key={h}
                type="button"
                onClick={() => setHours(h)}
                className="rounded-full border px-2.5 py-0.5 text-xs font-medium transition-colors"
                style={{
                  borderColor: hours === h ? "var(--accent-500)" : "var(--border)",
                  background: hours === h ? "var(--accent-50)" : "transparent",
                  color: hours === h ? "var(--accent-600)" : "var(--text-secondary)",
                }}
              >
                {h}h
              </button>
            ))}
          </div>
        </div>

        <div className="w-full">
          <label htmlFor="description" className="block text-sm font-medium text-gray-700 mb-1">
            Description
          </label>
          <textarea
            id="description"
            className={`
              block w-full rounded-md border px-3 py-2 text-sm shadow-sm
              placeholder:text-gray-400
              focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500
              disabled:bg-gray-50 disabled:text-gray-500 disabled:cursor-not-allowed
              ${errors.description ? "border-red-500 focus:ring-red-500 focus:border-red-500" : "border-gray-300"}
            `}
            placeholder="What did you work on?"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            rows={2}
            maxLength={500}
            required
            aria-invalid={errors.description ? "true" : undefined}
            aria-describedby={errors.description ? "description-error" : undefined}
          />
          {errors.description && (
            <p id="description-error" className="mt-1 text-sm text-red-600" role="alert">
              {errors.description}
            </p>
          )}
          <p className="mt-1 text-xs text-gray-600">{description.length}/500</p>
        </div>
      </div>

      <div className="flex items-center justify-end gap-3 pt-2">
        {onCancel && (
          <button type="button" onClick={onCancel} disabled={isLoading} className="ds-btn-outline">
            Cancel
          </button>
        )}
        <button type="submit" disabled={isLoading} className="ds-btn-primary">
          {isLoading ? "Saving…" : "Save entry"}
        </button>
      </div>
    </form>
  );
}
