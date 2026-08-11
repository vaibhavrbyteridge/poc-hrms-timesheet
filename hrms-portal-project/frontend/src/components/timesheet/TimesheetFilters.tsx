"use client";

import { useState, type FormEvent } from "react";
import { Button, Input } from "@/components/ui";

interface TimesheetFiltersProps {
  onFilter: (filters: { start_date?: string; end_date?: string; search?: string }) => void;
  isLoading?: boolean;
}

export function TimesheetFilters({ onFilter, isLoading = false }: TimesheetFiltersProps) {
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [search, setSearch] = useState("");

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    onFilter({
      start_date: startDate || undefined,
      end_date: endDate || undefined,
      search: search.trim() || undefined,
    });
  }

  function handleClear() {
    setStartDate("");
    setEndDate("");
    setSearch("");
    onFilter({});
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
        <Input
          label="Start Date"
          type="date"
          value={startDate}
          onChange={(e) => setStartDate(e.target.value)}
        />
        <Input
          label="End Date"
          type="date"
          value={endDate}
          onChange={(e) => setEndDate(e.target.value)}
        />
        <Input
          label="Search"
          type="text"
          placeholder="Search by description or Jira ref"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <div className="flex items-center gap-2">
          <Button type="submit" size="sm" disabled={isLoading}>
            Filter
          </Button>
          <Button type="button" variant="ghost" size="sm" onClick={handleClear} disabled={isLoading}>
            Clear
          </Button>
        </div>
      </div>
    </form>
  );
}
