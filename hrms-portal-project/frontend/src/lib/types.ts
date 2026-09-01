/** User roles */
export type UserRole = "user" | "manager" | "admin";

/** Timesheet entry status */
export type EntryStatus = "draft" | "submitted" | "approved";

/** Timesheet entry source */
export type EntrySource = "web" | "teams" | "ai_suggested" | "ai_agent";

/** Chat message source */
export type ChatSource = "web" | "teams";

/** Message role */
export type MessageRole = "user" | "assistant";

/** Notification type */
export type NotificationType = "reminder" | "suggestion";

/** Audit action type */
export type AuditAction = "create" | "update" | "delete";

/** User profile */
export interface UserProfile {
  id: string;
  email: string;
  name: string;
  employee_id: string;
  role: UserRole;
  manager_name: string | null;
  manager_email: string | null;
}

/** Timesheet entry */
export interface TimesheetEntry {
  id: string;
  user_id: string;
  entry_date: string;
  jira_ref: string;
  description: string;
  hours: number;
  status: EntryStatus;
  source: EntrySource;
  created_at: string;
  updated_at: string;
}

/** Create timesheet entry request */
export interface TimesheetCreate {
  entry_date: string;
  jira_ref: string;
  description: string;
  hours: number;
  source: EntrySource;
}

/** Update timesheet entry request */
export interface TimesheetUpdate {
  entry_date?: string;
  jira_ref?: string;
  description?: string;
  hours?: number;
}

/** Timesheet filter parameters */
export interface TimesheetFilter {
  start_date?: string;
  end_date?: string;
  search?: string;
  page?: number;
  page_size?: number;
}

/** Paginated response */
export interface PaginatedResult<T> {
  items: T[];
  total: number;
  page: number;
  pages: number;
}

/** Chat message */
export interface ChatMessage {
  message: string;
  source: ChatSource;
}

/** Conversation message from history */
export interface ConversationMessage {
  id: string;
  user_id: string;
  role: MessageRole;
  content: string;
  timestamp: string;
}

/** Chat response from AI */
export interface ChatResponse {
  reply: string;
  suggestions: SuggestionCard[];
  follow_up: string | null;
}

/** Suggestion card for AI responses */
export interface SuggestionCard {
  id: string;
  project_name: string;
  description: string;
  hours: number;
  jira_ref: string;
}

/** Audit log entry */
export interface AuditEntry {
  id: string;
  actor_id: string;
  action: AuditAction;
  entry_id: string | null;
  previous_values: Record<string, unknown> | null;
  new_values: Record<string, unknown> | null;
  timestamp: string;
}

/** Audit filter parameters */
export interface AuditFilter {
  start_date?: string;
  end_date?: string;
  user_id?: string;
  page?: number;
  page_size?: number;
}

/** Login request */
export interface LoginRequest {
  username: string;
  password: string;
}

/** Login response */
export interface LoginResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
}

/** API error response */
export interface ApiError {
  detail: string;
  correlation_id?: string;
  errors?: FieldError[];
}

/** Field-level validation error */
export interface FieldError {
  field: string;
  value_type: string;
  message: string;
}

/** Health check response */
export interface HealthResponse {
  status: string;
  database: string;
  cache: string;
}

/** Jira ticket */
export interface JiraTicket {
  ticket_id: string;
  summary: string;
  story_points: number | null;
  status: string;
  sprint_name: string | null;
}

/** Calendar event */
export interface CalendarEvent {
  name: string;
  start_time: string;
  end_time: string;
  attendees: string[];
}

// ============================================================================
// KPI Types
// ============================================================================

/** KPI Quarter */
export interface KPIQuarter {
  id: string;
  name: string;
  year: number;
  quarter: number;
  start_date: string;
  end_date: string;
  mandatory_count: number;
  is_active: boolean;
  created_by: string;
  created_at: string;
  kpi_count?: number;
  mandatory_kpi_count?: number;
}

/** KPI Definition */
export interface KPIDefinition {
  id: string;
  quarter_id: string;
  title: string;
  description: string | null;
  is_mandatory: boolean;
  order_index: number;
  created_at: string;
}

/** KPI with user's completion status */
export interface KPIWithCompletion extends KPIDefinition {
  is_completed: boolean;
  completion_note: string | null;
  completed_at: string | null;
}

/** KPI Quarter with KPIs */
export interface KPIQuarterWithKPIs extends KPIQuarter {
  kpis: KPIDefinition[];
}

/** KPI Quarter with user's progress */
export interface KPIQuarterWithProgress {
  id: string;
  name: string;
  year: number;
  quarter: number;
  start_date: string;
  end_date: string;
  mandatory_count: number;
  is_active: boolean;
  kpis: KPIWithCompletion[];
  total_kpis: number;
  completed_kpis: number;
  mandatory_completed: number;
}

/** KPI Completion update request */
export interface KPICompletionUpdate {
  is_completed: boolean;
  completion_note?: string | null;
}

/** KPI Quarter create request */
export interface KPIQuarterCreate {
  name: string;
  year: number;
  quarter: number;
  start_date: string;
  end_date: string;
  mandatory_count: number;
}

/** KPI Definition create request */
export interface KPIDefinitionCreate {
  title: string;
  description?: string | null;
  is_mandatory: boolean;
  order_index: number;
}

// ============================================================================
// Performance Dashboard Types
// ============================================================================

/** Score breakdown for performance */
export interface ScoreBreakdown {
  timesheet_compliance: number;
  jira_completion: number;
  kpi_progress: number;
  work_consistency: number;
  manager_rating: number;
  total: number;
}

/** Weekly trend data point */
export interface WeeklyTrendItem {
  week_start: string;
  week_label: string;
  hours: number;
  target: number;
}

/** Work utilization metrics */
export interface WorkUtilization {
  total_hours_logged: number;
  expected_hours: number;
  average_hours_per_day: number;
  days_worked: number;
  underutilized_days: number;
  overworked_days: number;
  workload_status: "Healthy" | "Underutilised" | "Overloaded";
  weekly_trend: WeeklyTrendItem[];
  monthly_trend: WeeklyTrendItem[];
}

/** Jira progress metrics */
export interface JiraProgress {
  tasks_assigned: number;
  tasks_completed: number;
  completion_rate: number;
  story_points_total: number;
  story_points_completed: number;
  status: "On Track" | "At Risk" | "Behind";
  ai_recommendation: string | null;
}

/** KPI progress metrics */
export interface KPIProgressMetrics {
  total_kpis: number;
  completed_kpis: number;
  mandatory_total: number;
  mandatory_completed: number;
  progress_percentage: number;
  days_remaining: number;
  deadline: string | null;
  status: "On Track" | "At Risk" | "Overdue";
  ai_recommendation: string | null;
}

/** Combined progress (Jira + KPI) */
export interface CombinedProgress {
  jira: JiraProgress;
  kpi: KPIProgressMetrics;
  overall_status: string;
  ai_recommendations: string[];
}

/** AI feedback */
export interface AIFeedback {
  summary: string;
  ai_priority?: string | null;
  strengths: string[];
  areas_for_attention: string[];
  upcoming_risks: string[];
  recommended_actions: string[];
}

/** Next action item */
export interface NextAction {
  priority: number;
  category: "jira" | "timesheet" | "kpi" | "workload";
  title: string;
  description: string;
  urgency: "low" | "medium" | "high" | "critical";
  due_info: string | null;
}

/** Complete performance dashboard */
export interface PerformanceDashboard {
  overall_score: number;
  score_breakdown: ScoreBreakdown;
  work_utilization: WorkUtilization;
  combined_progress: CombinedProgress;
  ai_feedback: AIFeedback;
  next_actions: NextAction[];
  period: string;
  generated_at: string;
}


// ============================================================================
// Time Utilization Types
// ============================================================================

/** Time utilization by source item for pie chart */
export interface TimeUtilizationBySourceItem {
  source: string;
  source_label: string;
  hours: number;
  percentage: number;
  color: string;
  entry_count: number;
}

/** Time utilization by source response */
export interface TimeUtilizationBySource {
  total_hours: number;
  breakdown: TimeUtilizationBySourceItem[];
  period: string;
  start_date: string;
  end_date: string;
}


// ============================================================================
// AI Feedback Generation Types
// ============================================================================

/** Generate AI feedback response */
export interface GenerateAIFeedbackResponse {
  ai_feedback: AIFeedback;
  next_actions: NextAction[];
  generated_at: string;
  is_ai_generated: boolean;
}
