"use client";

import { useState, useEffect, useCallback } from "react";
import { Card, CardHeader, CardContent, Button } from "@/components/ui";
import { ChatInterface } from "@/components/chat";
import { KPIProgressCard, KPIManagement } from "@/components/kpi";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { PaginatedResult, TimesheetEntry } from "@/lib/types";

interface PerformanceData {
  totalHoursThisMonth: number;
  totalEntriesThisMonth: number;
  averageHoursPerDay: number;
  projectBreakdown: { project: string; hours: number; percentage: number }[];
  weeklyTrend: { week: string; hours: number }[];
  statusBreakdown: { status: string; count: number }[];
}

function getCurrentMonthRange(): { start: string; end: string } {
  const now = new Date();
  const firstDay = new Date(now.getFullYear(), now.getMonth(), 1);
  const lastDay = new Date(now.getFullYear(), now.getMonth() + 1, 0);
  return {
    start: firstDay.toISOString().split("T")[0],
    end: lastDay.toISOString().split("T")[0],
  };
}

function getMonthName(): string {
  return new Date().toLocaleDateString("en-US", { month: "long", year: "numeric" });
}

type ViewTab = "overview" | "kpis" | "manage-kpis";

export default function PerformancePage() {
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState<ViewTab>("overview");
  const [data, setData] = useState<PerformanceData | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [showChat, setShowChat] = useState(true);

  const isAdmin = user?.role === "admin";

  const fetchPerformanceData = useCallback(async () => {
    setIsLoading(true);
    try {
      const { start, end } = getCurrentMonthRange();
      const result = await api.get<PaginatedResult<TimesheetEntry>>(
        `/timesheets?start_date=${start}&end_date=${end}&page_size=50`
      );

      let totalHours = 0;
      const projectHours: Record<string, number> = {};
      const uniqueDates = new Set<string>();
      const statusCounts: Record<string, number> = { draft: 0, submitted: 0, approved: 0 };
      const weeklyHours: Record<string, number> = {};

      for (const entry of result.items) {
        totalHours += entry.hours;
        uniqueDates.add(entry.entry_date);

        // Project breakdown
        const project = entry.jira_ref.split("-")[0];
        projectHours[project] = (projectHours[project] || 0) + entry.hours;

        // Status breakdown
        statusCounts[entry.status] = (statusCounts[entry.status] || 0) + 1;

        // Weekly trend
        const entryDate = new Date(entry.entry_date + "T00:00:00");
        const weekStart = new Date(entryDate);
        weekStart.setDate(entryDate.getDate() - entryDate.getDay() + 1);
        const weekKey = weekStart.toISOString().split("T")[0];
        weeklyHours[weekKey] = (weeklyHours[weekKey] || 0) + entry.hours;
      }

      // Calculate percentages for project breakdown
      const projectBreakdown = Object.entries(projectHours)
        .map(([project, hours]) => ({
          project,
          hours,
          percentage: totalHours > 0 ? (hours / totalHours) * 100 : 0,
        }))
        .sort((a, b) => b.hours - a.hours);

      // Status breakdown
      const statusBreakdown = Object.entries(statusCounts)
        .map(([status, count]) => ({ status, count }))
        .filter((s) => s.count > 0);

      // Weekly trend (sort by date)
      const weeklyTrend = Object.entries(weeklyHours)
        .map(([week, hours]) => ({
          week: new Date(week + "T00:00:00").toLocaleDateString("en-US", {
            month: "short",
            day: "numeric",
          }),
          hours,
        }))
        .sort((a, b) => a.week.localeCompare(b.week));

      const daysWorked = uniqueDates.size || 1;

      setData({
        totalHoursThisMonth: totalHours,
        totalEntriesThisMonth: result.items.length,
        averageHoursPerDay: totalHours / daysWorked,
        projectBreakdown,
        weeklyTrend,
        statusBreakdown,
      });
    } catch (err) {
      console.error("Failed to fetch performance data:", err);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchPerformanceData();
  }, [fetchPerformanceData]);

  const getProjectColor = (index: number): string => {
    const colors = [
      "bg-primary-500",
      "bg-purple-500",
      "bg-green-500",
      "bg-orange-500",
      "bg-pink-500",
      "bg-cyan-500",
    ];
    return colors[index % colors.length];
  };

  const getStatusColor = (status: string): string => {
    switch (status) {
      case "approved":
        return "bg-green-500";
      case "submitted":
        return "bg-blue-500";
      default:
        return "bg-gray-400";
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">My Performance</h1>
          <p className="text-gray-600 mt-1">{getMonthName()} Overview</p>
        </div>
        <div className="flex items-center gap-2">
          {/* Tab buttons */}
          <div className="flex items-center bg-white border border-gray-200 rounded-lg p-1 shadow-sm mr-2">
            <button
              onClick={() => setActiveTab("overview")}
              className={`px-3 py-1.5 text-sm font-medium rounded-md transition-all ${
                activeTab === "overview"
                  ? "bg-navy-900 text-white"
                  : "text-gray-600 hover:text-gray-900 hover:bg-gray-50"
              }`}
            >
              Overview
            </button>
            <button
              onClick={() => setActiveTab("kpis")}
              className={`px-3 py-1.5 text-sm font-medium rounded-md transition-all ${
                activeTab === "kpis"
                  ? "bg-navy-900 text-white"
                  : "text-gray-600 hover:text-gray-900 hover:bg-gray-50"
              }`}
            >
              My KPIs
            </button>
            {isAdmin && (
              <button
                onClick={() => setActiveTab("manage-kpis")}
                className={`px-3 py-1.5 text-sm font-medium rounded-md transition-all ${
                  activeTab === "manage-kpis"
                    ? "bg-navy-900 text-white"
                    : "text-gray-600 hover:text-gray-900 hover:bg-gray-50"
                }`}
              >
                Manage KPIs
              </button>
            )}
          </div>
          <button
            onClick={() => setShowChat(!showChat)}
            className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all ${
              showChat
                ? "bg-primary-100 text-primary-700 border border-primary-200"
                : "bg-gray-100 text-gray-700 border border-gray-200 hover:bg-gray-200"
            }`}
          >
            <span>💬</span>
            {showChat ? "Hide AI Chat" : "Show AI Chat"}
          </button>
        </div>
      </div>

      {/* KPI Management Tab (Admin only) */}
      {activeTab === "manage-kpis" && isAdmin && (
        <KPIManagement />
      )}

      {/* KPIs Tab */}
      {activeTab === "kpis" && (
        <div className={`grid gap-6 ${showChat ? "grid-cols-1 xl:grid-cols-3" : "grid-cols-1"}`}>
          <div className={showChat ? "xl:col-span-2" : ""}>
            <KPIProgressCard />
          </div>
          {showChat && (
            <div className="xl:col-span-1">
              <Card className="h-[calc(100vh-14rem)] flex flex-col sticky top-20">
                <CardHeader className="border-b border-gray-200 bg-gradient-to-r from-primary-50 to-purple-50">
                  <div className="flex items-center gap-2">
                    <span className="text-xl">🤖</span>
                    <div>
                      <h2 className="text-lg font-semibold text-navy-900">AI Performance Assistant</h2>
                      <p className="text-xs text-gray-500">Ask about your KPIs and progress</p>
                    </div>
                  </div>
                </CardHeader>
                <div className="flex-1 overflow-hidden">
                  <ChatInterface />
                </div>
              </Card>
            </div>
          )}
        </div>
      )}

      {/* Overview Tab */}
      {activeTab === "overview" && (
        <div className={`grid gap-6 ${showChat ? "grid-cols-1 xl:grid-cols-3" : "grid-cols-1"}`}>
          {/* Main Performance Content */}
          <div className={showChat ? "xl:col-span-2" : ""}>
            {isLoading ? (
              <Card>
                <CardContent className="py-12">
                  <div className="text-center text-gray-500 animate-pulse">
                    Loading performance data...
                  </div>
                </CardContent>
              </Card>
            ) : data ? (
              <div className="space-y-6">
                {/* Summary Cards */}
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <Card>
                    <CardContent className="py-4">
                      <p className="text-xs text-gray-500 uppercase tracking-wide">Total Hours</p>
                      <p className="text-3xl font-bold text-navy-900 mt-1">
                        {data.totalHoursThisMonth.toFixed(1)}h
                      </p>
                      <div className="mt-2">
                        <div className="w-full bg-gray-200 rounded-full h-1.5">
                          <div
                            className="bg-primary-600 h-1.5 rounded-full"
                            style={{
                              width: `${Math.min((data.totalHoursThisMonth / 160) * 100, 100)}%`,
                            }}
                          />
                        </div>
                        <p className="text-xs text-gray-400 mt-1">
                          {((data.totalHoursThisMonth / 160) * 100).toFixed(0)}% of 160h target
                        </p>
                      </div>
                    </CardContent>
                  </Card>

                  <Card>
                    <CardContent className="py-4">
                      <p className="text-xs text-gray-500 uppercase tracking-wide">Entries Logged</p>
                      <p className="text-3xl font-bold text-navy-900 mt-1">
                        {data.totalEntriesThisMonth}
                      </p>
                      <p className="text-xs text-gray-400 mt-2">
                        Across {data.projectBreakdown.length} projects
                      </p>
                    </CardContent>
                  </Card>

                  <Card>
                    <CardContent className="py-4">
                      <p className="text-xs text-gray-500 uppercase tracking-wide">Avg Hours/Day</p>
                      <p className="text-3xl font-bold text-navy-900 mt-1">
                        {data.averageHoursPerDay.toFixed(1)}h
                      </p>
                      <p className="text-xs text-gray-400 mt-2">
                        {data.averageHoursPerDay >= 8 ? "🎯 On target" : "📈 Below 8h target"}
                      </p>
                    </CardContent>
                  </Card>
                </div>

                {/* KPI Quick View Card */}
                <Card className="border-primary-100 bg-gradient-to-r from-primary-50/50 to-purple-50/50">
                  <CardContent className="py-4">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-3">
                        <span className="text-2xl">📋</span>
                        <div>
                          <p className="font-medium text-navy-900">Quarterly KPI Progress</p>
                          <p className="text-sm text-gray-500">Track and complete your quarterly goals</p>
                        </div>
                      </div>
                      <Button variant="secondary" onClick={() => setActiveTab("kpis")}>
                        View KPIs →
                      </Button>
                    </div>
                  </CardContent>
                </Card>

                {/* Charts Row */}
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                  {/* Project Breakdown */}
                  <Card>
                    <CardHeader>
                      <h2 className="text-lg font-semibold text-navy-900">Project Breakdown</h2>
                    </CardHeader>
                    <CardContent>
                      {data.projectBreakdown.length > 0 ? (
                        <div className="space-y-3">
                          {data.projectBreakdown.map((project, idx) => (
                            <div key={project.project}>
                              <div className="flex items-center justify-between text-sm mb-1">
                                <span className="font-medium text-gray-700">{project.project}</span>
                                <span className="text-gray-500">
                                  {project.hours.toFixed(1)}h ({project.percentage.toFixed(0)}%)
                                </span>
                              </div>
                              <div className="w-full bg-gray-100 rounded-full h-2">
                                <div
                                  className={`h-2 rounded-full ${getProjectColor(idx)}`}
                                  style={{ width: `${project.percentage}%` }}
                                />
                              </div>
                            </div>
                          ))}
                        </div>
                      ) : (
                        <p className="text-gray-500 text-sm text-center py-4">No project data</p>
                      )}
                    </CardContent>
                  </Card>

                  {/* Status Breakdown */}
                  <Card>
                    <CardHeader>
                      <h2 className="text-lg font-semibold text-navy-900">Entry Status</h2>
                    </CardHeader>
                    <CardContent>
                      {data.statusBreakdown.length > 0 ? (
                        <div className="space-y-3">
                          {data.statusBreakdown.map((status) => (
                            <div key={status.status} className="flex items-center gap-3">
                              <div className={`w-3 h-3 rounded-full ${getStatusColor(status.status)}`} />
                              <span className="flex-1 text-sm text-gray-700 capitalize">
                                {status.status}
                              </span>
                              <span className="text-sm font-medium text-gray-900">{status.count}</span>
                            </div>
                          ))}
                          <div className="pt-3 border-t border-gray-100">
                            <div className="flex items-center justify-between">
                              <span className="text-sm text-gray-600">Total Entries</span>
                              <span className="text-sm font-bold text-navy-900">
                                {data.totalEntriesThisMonth}
                              </span>
                            </div>
                          </div>
                        </div>
                      ) : (
                        <p className="text-gray-500 text-sm text-center py-4">No entries yet</p>
                      )}
                    </CardContent>
                  </Card>
                </div>

                {/* Weekly Trend */}
                <Card>
                  <CardHeader>
                    <h2 className="text-lg font-semibold text-navy-900">Weekly Hours Trend</h2>
                  </CardHeader>
                  <CardContent>
                    {data.weeklyTrend.length > 0 ? (
                      <div className="flex items-end gap-2 h-32">
                        {data.weeklyTrend.map((week, idx) => {
                          const maxHours = Math.max(...data.weeklyTrend.map((w) => w.hours), 40);
                          const height = (week.hours / maxHours) * 100;
                          return (
                            <div key={idx} className="flex-1 flex flex-col items-center">
                              <div
                                className="w-full bg-primary-500 rounded-t transition-all hover:bg-primary-600"
                                style={{ height: `${Math.max(height, 4)}%` }}
                                title={`${week.week}: ${week.hours.toFixed(1)}h`}
                              />
                              <span className="text-xs text-gray-500 mt-2 whitespace-nowrap">
                                {week.week}
                              </span>
                              <span className="text-xs font-medium text-gray-700">
                                {week.hours.toFixed(0)}h
                              </span>
                            </div>
                          );
                        })}
                      </div>
                    ) : (
                      <p className="text-gray-500 text-sm text-center py-4">No weekly data</p>
                    )}
                  </CardContent>
                </Card>
              </div>
            ) : (
              <Card>
                <CardContent className="py-12">
                  <div className="text-center text-gray-500">
                    Failed to load performance data.
                  </div>
                </CardContent>
              </Card>
            )}
          </div>

          {/* AI Chat Panel */}
          {showChat && (
            <div className="xl:col-span-1">
              <Card className="h-[calc(100vh-14rem)] flex flex-col sticky top-20">
                <CardHeader className="border-b border-gray-200 bg-gradient-to-r from-primary-50 to-purple-50">
                  <div className="flex items-center gap-2">
                    <span className="text-xl">🤖</span>
                    <div>
                      <h2 className="text-lg font-semibold text-navy-900">AI Performance Assistant</h2>
                      <p className="text-xs text-gray-500">Ask about your work patterns</p>
                    </div>
                  </div>
                </CardHeader>
                <div className="flex-1 overflow-hidden">
                  <ChatInterface />
                </div>
              </Card>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
