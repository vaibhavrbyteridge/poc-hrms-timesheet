"use client";

import { useState, useEffect, useCallback } from "react";
import { Card, CardHeader, CardContent } from "@/components/ui";
import { ChatInterface } from "@/components/chat";
import { KPIManagement } from "@/components/kpi";
import {
  OverallScoreCard,
  WorkUtilizationCard,
  CombinedProgressCard,
  AIFeedbackCard,
  NextActionsCard,
  TimeUtilizationPieChart,
} from "@/components/performance";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { PerformanceDashboard, AIFeedback, NextAction, GenerateAIFeedbackResponse } from "@/lib/types";

function getMonthName(): string {
  return new Date().toLocaleDateString("en-US", { month: "long", year: "numeric" });
}

type ViewTab = "overview" | "manage-kpis";
type PeriodFilter = "weekly" | "monthly";

// Default empty AI feedback state
const EMPTY_AI_FEEDBACK: AIFeedback = {
  summary: "",
  strengths: [],
  areas_for_attention: [],
  upcoming_risks: [],
  recommended_actions: [],
};

export default function PerformancePage() {
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState<ViewTab>("overview");
  const [period, setPeriod] = useState<PeriodFilter>("monthly");
  const [dashboard, setDashboard] = useState<PerformanceDashboard | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [showChat, setShowChat] = useState(true);
  const [error, setError] = useState<string | null>(null);
  
  // AI Feedback state (separate from dashboard)
  const [aiFeedback, setAiFeedback] = useState<AIFeedback>(EMPTY_AI_FEEDBACK);
  const [nextActions, setNextActions] = useState<NextAction[]>([]);
  const [isAIGenerated, setIsAIGenerated] = useState(false);
  const [isGeneratingAI, setIsGeneratingAI] = useState(false);

  // Manager can manage KPIs (admin and manager roles)
  const isManager = user?.role === "admin" || user?.role === "manager";

  const fetchDashboard = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const result = await api.get<PerformanceDashboard>(
        `/performance/dashboard?period=${period}`
      );
      setDashboard(result);
    } catch (err) {
      console.error("Failed to fetch performance dashboard:", err);
      setError("Failed to load performance data. Please try again.");
    } finally {
      setIsLoading(false);
    }
  }, [period]);

  // Generate AI Feedback using LLM
  const generateAIFeedback = useCallback(async () => {
    setIsGeneratingAI(true);
    setError(null);
    try {
      const result = await api.post<GenerateAIFeedbackResponse>(
        `/performance/generate-ai-feedback`,
        { period }
      );
      setAiFeedback(result.ai_feedback);
      setNextActions(result.next_actions);
      setIsAIGenerated(true);
    } catch (err) {
      console.error("Failed to generate AI feedback:", err);
      setError("Failed to generate AI feedback. Please try again.");
    } finally {
      setIsGeneratingAI(false);
    }
  }, [period]);

  useEffect(() => {
    fetchDashboard();
  }, [fetchDashboard]);

  // Reset AI feedback when period changes
  useEffect(() => {
    setIsAIGenerated(false);
    setAiFeedback(EMPTY_AI_FEEDBACK);
    setNextActions([]);
  }, [period]);

  // AI Chat Panel component (reusable across tabs)
  const AIChatPanel = () => (
    <div className="xl:col-span-1">
      <Card className="h-[calc(100vh-14rem)] flex flex-col sticky top-20">
        <CardHeader className="border-b border-gray-200 bg-gradient-to-r from-primary-50 to-purple-50">
          <div className="flex items-center gap-2">
            <div className="w-9 h-9 rounded-full bg-primary-100 flex items-center justify-center">
              <svg className="w-5 h-5 text-primary-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z" />
              </svg>
            </div>
            <div>
              <h2 className="text-lg font-semibold text-navy-900">AI Performance Assistant</h2>
              <p className="text-xs text-gray-500">Ask about your work patterns and KPIs</p>
            </div>
          </div>
        </CardHeader>
        <div className="flex-1 overflow-hidden">
          <ChatInterface />
        </div>
      </Card>
    </div>
  );

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">My Performance</h1>
          <p className="text-gray-600 mt-1">{getMonthName()} Overview</p>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          {/* Generate AI Feedback Button */}
          <button
            onClick={generateAIFeedback}
            disabled={isGeneratingAI || isLoading}
            className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all ${
              isAIGenerated
                ? "bg-green-100 text-green-700 border border-green-200 hover:bg-green-200"
                : "bg-gradient-to-r from-indigo-500 to-purple-600 text-white hover:from-indigo-600 hover:to-purple-700 shadow-md hover:shadow-lg"
            } disabled:opacity-50 disabled:cursor-not-allowed`}
          >
            {isGeneratingAI ? (
              <>
                <svg className="w-4 h-4 animate-spin" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                </svg>
                Generating...
              </>
            ) : (
              <>
                <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z" />
                </svg>
                {isAIGenerated ? "Regenerate AI Feedback" : "Generate AI Feedback"}
              </>
            )}
          </button>

          {/* Period filter */}
          <div className="flex items-center bg-white border border-gray-200 rounded-lg p-1 shadow-sm">
            <button
              onClick={() => setPeriod("weekly")}
              className={`px-3 py-1.5 text-sm font-medium rounded-md transition-all ${
                period === "weekly"
                  ? "bg-primary-600 text-white"
                  : "text-gray-600 hover:text-gray-900 hover:bg-gray-50"
              }`}
            >
              Weekly
            </button>
            <button
              onClick={() => setPeriod("monthly")}
              className={`px-3 py-1.5 text-sm font-medium rounded-md transition-all ${
                period === "monthly"
                  ? "bg-primary-600 text-white"
                  : "text-gray-600 hover:text-gray-900 hover:bg-gray-50"
              }`}
            >
              Monthly
            </button>
          </div>

          {/* Tab buttons - only show if manager */}
          {isManager && (
            <div className="flex items-center bg-white border border-gray-200 rounded-lg p-1 shadow-sm">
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
                onClick={() => setActiveTab("manage-kpis")}
                className={`px-3 py-1.5 text-sm font-medium rounded-md transition-all ${
                  activeTab === "manage-kpis"
                    ? "bg-navy-900 text-white"
                    : "text-gray-600 hover:text-gray-900 hover:bg-gray-50"
                }`}
              >
                Manage KPIs
              </button>
            </div>
          )}

          <button
            onClick={() => setShowChat(!showChat)}
            className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all ${
              showChat
                ? "bg-primary-100 text-primary-700 border border-primary-200"
                : "bg-gray-100 text-gray-700 border border-gray-200 hover:bg-gray-200"
            }`}
          >
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
            </svg>
            {showChat ? "Hide AI Chat" : "Show AI Chat"}
          </button>

          {/* Refresh button */}
          <button
            onClick={fetchDashboard}
            disabled={isLoading}
            className="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-gray-100 text-gray-700 border border-gray-200 hover:bg-gray-200 transition-all disabled:opacity-50"
          >
            <svg className={`w-4 h-4 ${isLoading ? "animate-spin" : ""}`} fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
            </svg>
            Refresh
          </button>
        </div>
      </div>

      {/* Error State */}
      {error && (
        <Card className="bg-red-50 border-red-200">
          <CardContent className="py-4">
            <div className="flex items-center gap-2 text-red-700">
              <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
              </svg>
              <p>{error}</p>
              <button
                onClick={fetchDashboard}
                className="ml-auto text-sm underline hover:no-underline"
              >
                Retry
              </button>
            </div>
          </CardContent>
        </Card>
      )}

      {/* KPI Management Tab (Manager only) */}
      {activeTab === "manage-kpis" && isManager && (
        <div className={`grid gap-6 ${showChat ? "grid-cols-1 xl:grid-cols-3" : "grid-cols-1"}`}>
          <div className={showChat ? "xl:col-span-2" : ""}>
            <KPIManagement />
          </div>
          {showChat && <AIChatPanel />}
        </div>
      )}

      {/* Overview Tab - New Enhanced Layout */}
      {activeTab === "overview" && (
        <div className={`grid gap-6 ${showChat ? "grid-cols-1 xl:grid-cols-3" : "grid-cols-1"}`}>
          {/* Main Performance Content */}
          <div className={showChat ? "xl:col-span-2" : ""}>
            <div className="space-y-6">
              {/* Top Row: What Should I Do Next (Hero Section) - Now AI Generated */}
              <NextActionsCard
                actions={nextActions}
                isLoading={isGeneratingAI}
                isGenerated={isAIGenerated}
              />

              {/* Second Row: Score + Utilization + Time by Source */}
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <OverallScoreCard
                  score={dashboard?.overall_score || 0}
                  breakdown={dashboard?.score_breakdown || {
                    timesheet_compliance: 0,
                    jira_completion: 0,
                    kpi_progress: 0,
                    work_consistency: 0,
                    manager_rating: 0,
                    total: 0,
                  }}
                  isLoading={isLoading}
                />

                <WorkUtilizationCard
                  data={dashboard?.work_utilization || {
                    total_hours_logged: 0,
                    expected_hours: 0,
                    average_hours_per_day: 0,
                    days_worked: 0,
                    underutilized_days: 0,
                    overworked_days: 0,
                    workload_status: "Healthy",
                    weekly_trend: [],
                    monthly_trend: [],
                  }}
                  isLoading={isLoading}
                />

                <TimeUtilizationPieChart period={period} />
              </div>

              {/* Third Row: Combined Progress (KPI/KRA + Jira) */}
              <CombinedProgressCard
                data={dashboard?.combined_progress || {
                  jira: {
                    tasks_assigned: 0,
                    tasks_completed: 0,
                    completion_rate: 0,
                    story_points_total: 0,
                    story_points_completed: 0,
                    status: "On Track",
                    ai_recommendation: null,
                  },
                  kpi: {
                    total_kpis: 0,
                    completed_kpis: 0,
                    mandatory_total: 0,
                    mandatory_completed: 0,
                    progress_percentage: 0,
                    days_remaining: 0,
                    deadline: null,
                    status: "On Track",
                    ai_recommendation: null,
                  },
                  overall_status: "On Track",
                  ai_recommendations: [],
                }}
                isLoading={isLoading}
              />

              {/* Fourth Row: AI Feedback - Now AI Generated */}
              <AIFeedbackCard
                data={aiFeedback}
                isLoading={isGeneratingAI}
                isGenerated={isAIGenerated}
              />
            </div>
          </div>

          {/* AI Chat Panel */}
          {showChat && <AIChatPanel />}
        </div>
      )}
    </div>
  );
}
