"use client";

import { TodayEntries } from "@/components/dashboard/TodayEntries";
import { WeeklySummary } from "@/components/dashboard/WeeklySummary";
import { JiraTasks } from "@/components/dashboard/JiraTasks";
import { UpcomingEvents } from "@/components/dashboard/UpcomingEvents";
import { MyPerformanceCard } from "@/components/dashboard/MyPerformanceCard";

/**
 * Dashboard page displaying:
 * - Today's timesheet entries
 * - Weekly hours summary (Mon-Sun)
 * - My Performance card with link to performance page
 * - Assigned Jira tasks
 * - Upcoming calendar events (7 days)
 *
 * Each section loads independently. If a section fails,
 * it shows an error with retry while other sections render normally.
 *
 * Validates: Requirements 17.2, 17.8
 */
export default function DashboardPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-navy-900">Dashboard</h1>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <TodayEntries />
        <WeeklySummary />
        <MyPerformanceCard />
        <UpcomingEvents />
        <JiraTasks />
      </div>
    </div>
  );
}
