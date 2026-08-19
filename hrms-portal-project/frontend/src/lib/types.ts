/** User roles */
export type UserRole = "user" | "admin";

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
