# HRMS Timesheet AI - Architecture Documentation

## Table of Contents
1. [Project Architecture Overview](#1-project-architecture-overview)
2. [AI Chat Call Flow](#2-ai-chat-call-flow)
3. [Database Schema & Usage](#3-database-schema--usage)

---

## 1. Project Architecture Overview

### High-Level Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                                    FRONTEND                                              │
│  ┌─────────────────────────────────────────────────────────────────────────────────┐    │
│  │                         React/Next.js Web Application                            │    │
│  │    ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐           │    │
│  │    │  Chat UI    │  │  Dashboard  │  │  Timesheet  │  │   Login     │           │    │
│  │    │  Component  │  │   View      │  │    View     │  │    Page     │           │    │
│  │    └──────┬──────┘  └─────────────┘  └─────────────┘  └─────────────┘           │    │
│  └───────────│──────────────────────────────────────────────────────────────────────┘    │
└──────────────│──────────────────────────────────────────────────────────────────────────┘
               │ HTTP/REST (JSON)
               ▼
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              BACKEND (FastAPI)                                           │
│  ┌─────────────────────────────────────────────────────────────────────────────────┐    │
│  │                              API Layer (Routers)                                 │    │
│  │  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐       │    │
│  │  │  /auth  │ │  /chat  │ │/timesheet│ │  /jira  │ │/calendar│ │  /kpi   │       │    │
│  │  └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘       │    │
│  └───────│──────────│──────────│──────────│──────────│──────────│──────────────────┘    │
│          │          │          │          │          │          │                        │
│  ┌───────▼──────────▼──────────▼──────────▼──────────▼──────────▼──────────────────┐    │
│  │                            Service Layer                                         │    │
│  │  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐                │    │
│  │  │AuthService  │ │ChatService  │ │TimesheetSvc │ │TaskSyncSvc  │                │    │
│  │  └─────────────┘ └──────┬──────┘ └─────────────┘ └─────────────┘                │    │
│  │                         │                                                        │    │
│  │  ┌──────────────────────▼────────────────────────────────────────────────┐      │    │
│  │  │                 STRANDS AGENT ORCHESTRATOR                             │      │    │
│  │  │  ┌────────────────────────────────────────────────────────────────┐   │      │    │
│  │  │  │                    TimesheetOrchestrator                        │   │      │    │
│  │  │  │  • Manages Strands Agent lifecycle                              │   │      │    │
│  │  │  │  • Handles confirmation workflow for write operations           │   │      │    │
│  │  │  │  • Injects secure user context                                  │   │      │    │
│  │  │  └────────────────────────────────────────────────────────────────┘   │      │    │
│  │  │                              │                                         │      │    │
│  │  │  ┌───────────────────────────▼────────────────────────────────────┐   │      │    │
│  │  │  │                     Strands Agent                               │   │      │    │
│  │  │  │  • LiteLLM/Groq Model (openai/gpt-oss-120b)                    │   │      │    │
│  │  │  │  • System Prompt for Timesheet Assistant                        │   │      │    │
│  │  │  │  • 14 Registered Tools                                          │   │      │    │
│  │  │  └───────────────────────────┬────────────────────────────────────┘   │      │    │
│  │  │                              │                                         │      │    │
│  │  │  ┌───────────────────────────▼────────────────────────────────────┐   │      │    │
│  │  │  │                       TOOLS                                     │   │      │    │
│  │  │  │  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐               │   │      │    │
│  │  │  │  │ Jira Tools  │ │Calendar Tool│ │ Teams Tool  │               │   │      │    │
│  │  │  │  │get_jira_    │ │get_calendar_│ │get_teams_   │               │   │      │    │
│  │  │  │  │tickets      │ │events       │ │meetings     │               │   │      │    │
│  │  │  │  └─────────────┘ └─────────────┘ └─────────────┘               │   │      │    │
│  │  │  │  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐               │   │      │    │
│  │  │  │  │ Task Tools  │ │Timesheet    │ │  KPI Tool   │               │   │      │    │
│  │  │  │  │get_active,  │ │Tools        │ │retrieve_kpi │               │   │      │    │
│  │  │  │  │create,update│ │log,delete,  │ │_data        │               │   │      │    │
│  │  │  │  │complete,    │ │retrieve     │ │             │               │   │      │    │
│  │  │  │  │refresh      │ │             │ │             │               │   │      │    │
│  │  │  │  └─────────────┘ └─────────────┘ └─────────────┘               │   │      │    │
│  │  │  └────────────────────────────────────────────────────────────────┘   │      │    │
│  │  └───────────────────────────────────────────────────────────────────────┘      │    │
│  │                                                                                  │    │
│  │  ┌─────────────────────────────────────────────────────────────────────────┐    │    │
│  │  │                    External Service Integrations                         │    │    │
│  │  │  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐        │    │    │
│  │  │  │JiraService  │ │CalendarSvc  │ │   Teams     │ │ KpiService  │        │    │    │
│  │  │  │(Atlassian)  │ │(MS Graph)   │ │ (MS Graph)  │ │             │        │    │    │
│  │  │  └──────┬──────┘ └──────┬──────┘ └──────┬──────┘ └─────────────┘        │    │    │
│  │  └─────────│───────────────│───────────────│────────────────────────────────┘    │    │
│  └────────────│───────────────│───────────────│─────────────────────────────────────┘    │
└───────────────│───────────────│───────────────│──────────────────────────────────────────┘
                │               │               │
                ▼               ▼               ▼
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                            EXTERNAL SERVICES                                             │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐    │
│  │   Jira Cloud    │  │ Microsoft Graph │  │    MS Teams     │  │   Groq API      │    │
│  │   (Atlassian)   │  │   (Calendar)    │  │   (Meetings)    │  │   (LLM)         │    │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘  └─────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────────────────┘

                                        │
                                        │ SQLAlchemy Async
                                        ▼
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              DATABASE (SQLite)                                           │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐       │
│  │   users     │ │ todo_tasks  │ │ timesheet_  │ │conversation_│ │ audit_logs  │       │
│  │             │ │             │ │  entries    │ │  messages   │ │             │       │
│  └─────────────┘ └─────────────┘ └─────────────┘ └─────────────┘ └─────────────┘       │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

### Component Descriptions

| Component | Description |
|-----------|-------------|
| **Frontend** | React/Next.js web app with chat interface, dashboard, and timesheet views |
| **API Layer** | FastAPI routers handling HTTP requests with JWT authentication |
| **Service Layer** | Business logic services for chat, timesheet, auth, etc. |
| **Strands Orchestrator** | Main AI coordinator using Strands Agents framework |
| **Strands Agent** | LLM-powered agent that autonomously decides which tools to call |
| **Tools** | 14 thin wrapper functions that interface with services |
| **External Services** | Jira, MS Graph Calendar, MS Teams, Groq LLM |
| **Database** | SQLite with async support via aiosqlite |

---

## 2. AI Chat Call Flow

### Detailed Flow Diagram

```
┌──────────────────────────────────────────────────────────────────────────────────────────┐
│                              AI CHAT MESSAGE FLOW                                         │
└──────────────────────────────────────────────────────────────────────────────────────────┘

  User                Frontend              Backend                    Strands Agent
   │                     │                     │                            │
   │  "What did I       │                     │                            │
   │   work on today?"  │                     │                            │
   │ ──────────────────>│                     │                            │
   │                    │                     │                            │
   │                    │ POST /api/chat/     │                            │
   │                    │ message             │                            │
   │                    │ {message, source}   │                            │
   │                    │ + JWT Bearer Token  │                            │
   │                    │────────────────────>│                            │
   │                    │                     │                            │
   │                    │                     │ ┌──────────────────────┐   │
   │                    │                     │ │1. Authenticate JWT    │   │
   │                    │                     │ │   Extract user_id     │   │
   │                    │                     │ └──────────────────────┘   │
   │                    │                     │                            │
   │                    │                     │ ┌──────────────────────┐   │
   │                    │                     │ │2. ChatService.       │   │
   │                    │                     │ │   process_message()  │   │
   │                    │                     │ └──────────┬───────────┘   │
   │                    │                     │            │               │
   │                    │                     │ ┌──────────▼───────────┐   │
   │                    │                     │ │3. Persist user msg   │   │
   │                    │                     │ │   to conversation_   │   │
   │                    │                     │ │   messages table     │   │
   │                    │                     │ └──────────┬───────────┘   │
   │                    │                     │            │               │
   │                    │                     │ ┌──────────▼───────────┐   │
   │                    │                     │ │4. Check if first     │   │
   │                    │                     │ │   interaction →      │   │
   │                    │                     │ │   trigger sync from  │   │
   │                    │                     │ │   external sources   │   │
   │                    │                     │ └──────────┬───────────┘   │
   │                    │                     │            │               │
   │                    │                     │ ┌──────────▼───────────┐   │
   │                    │                     │ │5. Load conversation  │   │
   │                    │                     │ │   history (last 5)   │   │
   │                    │                     │ └──────────┬───────────┘   │
   │                    │                     │            │               │
   │                    │                     │ ┌──────────▼───────────┐   │
   │                    │                     │ │6. Get Orchestrator   │   │
   │                    │                     │ │   (singleton)        │   │
   │                    │                     │ └──────────┬───────────┘   │
   │                    │                     │            │               │
   │                    │                     │            │ process_message()
   │                    │                     │            │──────────────────>│
   │                    │                     │            │                   │
   │                    │                     │            │  ┌────────────────▼────────────┐
   │                    │                     │            │  │7. UserContextManager sets   │
   │                    │                     │            │  │   secure context (user_id,  │
   │                    │                     │            │  │   target_date)              │
   │                    │                     │            │  └────────────────┬────────────┘
   │                    │                     │            │                   │
   │                    │                     │            │  ┌────────────────▼────────────┐
   │                    │                     │            │  │8. Check for pending         │
   │                    │                     │            │  │   confirmation (write ops)  │
   │                    │                     │            │  │   → None in this case       │
   │                    │                     │            │  └────────────────┬────────────┘
   │                    │                     │            │                   │
   │                    │                     │            │  ┌────────────────▼────────────┐
   │                    │                     │            │  │9. Invoke Strands Agent      │
   │                    │                     │            │  │   with message + history    │
   │                    │                     │            │  └────────────────┬────────────┘
   │                    │                     │            │                   │
   │                    │                     │            │                   │
   │                    │                     │            │   ┌───────────────▼────────────┐
   │                    │                     │            │   │      STRANDS AGENT         │
   │                    │                     │            │   │                            │
   │                    │                     │            │   │  10. LLM analyzes request  │
   │                    │                     │            │   │      "What did I work on?" │
   │                    │                     │            │   │      → Needs multiple      │
   │                    │                     │            │   │        data sources        │
   │                    │                     │            │   │                            │
   │                    │                     │            │   │  11. Agent calls tools:    │
   │                    │                     │            │   │      ┌──────────────────┐  │
   │                    │                     │            │   │      │get_active_tasks()│  │
   │                    │                     │            │   │      └────────┬─────────┘  │
   │                    │                     │            │   │               │            │
   │                    │                     │            │   │               ▼            │
   │                    │                     │            │   │      ┌──────────────────┐  │
   │                    │                     │            │   │      │Query todo_tasks  │  │
   │                    │                     │            │   │      │table via run_    │  │
   │                    │                     │            │   │      │async()           │  │
   │                    │                     │            │   │      └────────┬─────────┘  │
   │                    │                     │            │   │               │            │
   │                    │                     │            │   │      Returns task list    │
   │                    │                     │            │   │                            │
   │                    │                     │            │   │  12. LLM may call more:    │
   │                    │                     │            │   │      • get_jira_tickets()  │
   │                    │                     │            │   │      • get_calendar_events │
   │                    │                     │            │   │      • retrieve_timesheet  │
   │                    │                     │            │   │                            │
   │                    │                     │            │   │  13. LLM formats response  │
   │                    │                     │            │   │      with task summary     │
   │                    │                     │            │   └───────────────┬────────────┘
   │                    │                     │            │                   │
   │                    │                     │            │<──────────────────┘
   │                    │                     │            │  OrchestratorResponse
   │                    │                     │            │  (reply, suggestions)
   │                    │                     │            │
   │                    │                     │ ┌──────────▼───────────┐   │
   │                    │                     │ │14. Persist assistant │   │
   │                    │                     │ │    message to        │   │
   │                    │                     │ │    conversation_     │   │
   │                    │                     │ │    messages table    │   │
   │                    │                     │ └──────────┬───────────┘   │
   │                    │                     │            │               │
   │                    │<────────────────────│────────────┘               │
   │                    │  ChatResponse       │                            │
   │                    │  {reply,suggestions}│                            │
   │                    │                     │                            │
   │<───────────────────│                     │                            │
   │  Display response  │                     │                            │
   │  in chat UI        │                     │                            │
```

### Write Operation Flow (with Confirmation)

```
┌──────────────────────────────────────────────────────────────────────────────────────────┐
│                        WRITE OPERATION CONFIRMATION FLOW                                  │
└──────────────────────────────────────────────────────────────────────────────────────────┘

  User                    Orchestrator              Strands Agent           Database
   │                           │                         │                     │
   │ "Log my timesheet"        │                         │                     │
   │ ─────────────────────────>│                         │                     │
   │                           │                         │                     │
   │                           │ invoke agent            │                     │
   │                           │ ───────────────────────>│                     │
   │                           │                         │                     │
   │                           │                         │  1. LLM recognizes  │
   │                           │                         │     this is a WRITE │
   │                           │                         │     operation       │
   │                           │                         │                     │
   │                           │                         │  2. Calls           │
   │                           │                         │     get_active_     │
   │                           │                         │     tasks() to get  │
   │                           │                         │     completed tasks │
   │                           │                         │─────────────────────>│
   │                           │                         │<─────────────────────│
   │                           │                         │  task list          │
   │                           │                         │                     │
   │                           │                         │  3. LLM prepares    │
   │                           │                         │     confirmation    │
   │                           │                         │     message per     │
   │                           │                         │     SYSTEM_PROMPT   │
   │                           │<────────────────────────│                     │
   │                           │  Response with          │                     │
   │                           │  confirmation request   │                     │
   │                           │                         │                     │
   │<──────────────────────────│                         │                     │
   │ "I'll log these entries:  │                         │                     │
   │  • SCRUM-42 — 4h          │                         │                     │
   │  • Meeting — 1h           │                         │                     │
   │  Total: 5h                │                         │                     │
   │                           │                         │                     │
   │  Please confirm you       │                         │                     │
   │  want me to proceed."     │                         │                     │
   │                           │                         │                     │
   │ "Yes, confirm"            │                         │                     │
   │ ─────────────────────────>│                         │                     │
   │                           │                         │                     │
   │                           │  4. Check pending       │                     │
   │                           │     action store        │                     │
   │                           │  5. User confirmed      │                     │
   │                           │     → Execute action    │                     │
   │                           │                         │                     │
   │                           │ invoke agent again      │                     │
   │                           │ ───────────────────────>│                     │
   │                           │                         │                     │
   │                           │                         │  6. LLM calls       │
   │                           │                         │     log_tasks_to_   │
   │                           │                         │     timesheet()     │
   │                           │                         │                     │
   │                           │                         │─────────────────────>│
   │                           │                         │  INSERT INTO        │
   │                           │                         │  timesheet_entries  │
   │                           │                         │                     │
   │                           │                         │  UPDATE todo_tasks  │
   │                           │                         │  SET logged=true    │
   │                           │                         │<─────────────────────│
   │                           │                         │  Success            │
   │                           │<────────────────────────│                     │
   │<──────────────────────────│                         │                     │
   │ "✅ Logged 5h to          │                         │                     │
   │    timesheet"             │                         │                     │
```

### Key Points in the Flow

1. **Authentication First**: JWT token is validated before any processing
2. **Message Persistence**: Both user and assistant messages are saved immediately
3. **Secure Context**: User ID comes from JWT, not from the LLM (prevents impersonation)
4. **Autonomous Tool Calling**: The LLM decides which tools to call based on the request
5. **Confirmation for Writes**: Write operations show a preview and require explicit "yes"
6. **Multi-Tool Queries**: Single request can trigger multiple tool calls (Jira + Calendar + Tasks)

---

## 3. Database Schema & Usage

### Entity Relationship Diagram

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                              DATABASE SCHEMA (SQLite)                                   │
└────────────────────────────────────────────────────────────────────────────────────────┘

  ┌─────────────────────────┐
  │         users           │
  │─────────────────────────│
  │ PK id          UUID     │
  │    email       VARCHAR  │◄─────────────────────────────────────────────────┐
  │    name        VARCHAR  │                                                   │
  │    employee_id VARCHAR  │                                                   │
  │    password_hash VARCHAR│                                                   │
  │    role        ENUM     │                                                   │
  │    manager_name VARCHAR │                                                   │
  │    manager_email VARCHAR│                                                   │
  │    timezone    VARCHAR  │                                                   │
  │    jira_account_id      │                                                   │
  │    ms_graph_token_enc   │                                                   │
  │    created_at  DATETIME │                                                   │
  │    updated_at  DATETIME │                                                   │
  └─────────────────────────┘                                                   │
              │                                                                  │
              │ 1:N                                                              │
              ▼                                                                  │
  ┌─────────────────────────┐      ┌─────────────────────────┐                  │
  │      todo_tasks         │      │   timesheet_entries     │                  │
  │─────────────────────────│      │─────────────────────────│                  │
  │ PK id          UUID     │      │ PK id          UUID     │                  │
  │ FK user_id     UUID     │──┐   │ FK user_id     UUID     │──────────────────┤
  │    source      VARCHAR  │  │   │    entry_date  DATE     │                  │
  │    external_id VARCHAR  │  │   │    jira_ref    VARCHAR  │                  │
  │    title       VARCHAR  │  │   │    description VARCHAR  │                  │
  │    description TEXT     │  │   │    hours       DECIMAL  │                  │
  │    project_name VARCHAR │  │   │    status      ENUM     │                  │
  │    jira_ref    VARCHAR  │  │   │    source      ENUM     │                  │
  │    estimated_hours FLOAT│  │   │    created_at  DATETIME │                  │
  │    actual_hours FLOAT   │  │   │    updated_at  DATETIME │                  │
  │    start_time  DATETIME │  │   └─────────────────────────┘                  │
  │    end_time    DATETIME │  │                                                │
  │    status      VARCHAR  │  │   ┌─────────────────────────┐                  │
  │    task_type   VARCHAR  │  │   │ conversation_messages   │                  │
  │    story_points FLOAT   │  │   │─────────────────────────│                  │
  │    category    VARCHAR  │  │   │ PK id          UUID     │                  │
  │    confidence  VARCHAR  │  │   │ FK user_id     UUID     │──────────────────┤
  │    raw_data    JSON     │  │   │    role        ENUM     │                  │
  │    fetched_at  DATETIME │  │   │    content     TEXT     │                  │
  │    created_at  DATETIME │  │   │    timestamp   DATETIME │                  │
  │    updated_at  DATETIME │  │   └─────────────────────────┘                  │
  │    completed_at DATETIME│  │                                                │
  │    logged_to_timesheet  │  │   ┌─────────────────────────┐                  │
  │    hours_worked_total   │  │   │      audit_logs         │                  │
  │                         │  │   │─────────────────────────│                  │
  │ UNIQUE(user_id,source,  │  │   │ PK id          UUID     │                  │
  │        external_id)     │  │   │ FK user_id     UUID     │──────────────────┘
  └─────────────────────────┘  │   │    action      VARCHAR  │
                               │   │    entity_type VARCHAR  │
                               │   │    entity_id   UUID     │
                               │   │    old_value   JSON     │
                               │   │    new_value   JSON     │
                               │   │    timestamp   DATETIME │
                               │   └─────────────────────────┘
                               │
                               │
                               ▼
  ┌──────────────────────────────────────────────────────────────────────────────────────┐
  │                              LEGEND                                                   │
  │  ─────────────────────────────────────────────────────────────────────────────────   │
  │  PK = Primary Key    FK = Foreign Key    1:N = One-to-Many Relationship              │
  └──────────────────────────────────────────────────────────────────────────────────────┘
```

### Table Purposes & Usage in AI Flow

#### 1. **users** - User Identity & Authentication
| Column | Purpose | Used By |
|--------|---------|---------|
| `id` | Primary identifier | All queries filter by user_id |
| `email` | Login identifier | AuthService |
| `jira_account_id` | Maps to Jira user | JiraService |
| `ms_graph_token_encrypted` | OAuth token for MS Graph | CalendarService, TeamsService |

**Usage in AI Flow**: User ID from JWT is used to scope ALL queries. The LLM never sees or controls the user_id.

---

#### 2. **todo_tasks** - Agent's Working Memory
| Column | Purpose | Used By |
|--------|---------|---------|
| `source` | Origin: 'jira', 'calendar', 'teams_call', 'user_input', 'kpi_kra' | TaskSyncService, Tools |
| `external_id` | Deduplication key from source | Prevents duplicate syncing |
| `status` | 'active', 'completed', 'cancelled' | All task queries |
| `logged_to_timesheet` | Prevents double-logging | log_tasks_to_timesheet() |
| `hours_worked_total` | Accumulated work time | Partial completion tracking |

**Usage in AI Flow**:
```
┌────────────────────────────────────────────────────────────────────────────────────┐
│                         todo_tasks USAGE IN AI FLOW                                 │
└────────────────────────────────────────────────────────────────────────────────────┘

  First Chat               Subsequent Chats              Logging Flow
       │                         │                            │
       ▼                         ▼                            ▼
  ┌──────────┐            ┌──────────────┐            ┌───────────────┐
  │ No tasks │            │get_active_   │            │log_tasks_to_  │
  │ exist?   │            │tasks() tool  │            │timesheet()    │
  └────┬─────┘            └──────┬───────┘            └───────┬───────┘
       │                         │                            │
       ▼                         ▼                            ▼
  ┌──────────────┐        ┌──────────────────┐        ┌───────────────────┐
  │TaskSyncSvc   │        │SELECT * FROM     │        │SELECT * FROM      │
  │.sync_user_   │        │todo_tasks        │        │todo_tasks WHERE   │
  │tasks()       │        │WHERE user_id=?   │        │status='completed' │
  └──────┬───────┘        │AND status IN     │        │AND logged=false   │
         │                │('active',        │        └───────┬───────────┘
         ▼                │'completed')      │                │
  ┌──────────────┐        └──────────────────┘                ▼
  │ INSERT INTO  │                                     ┌───────────────────┐
  │ todo_tasks   │                                     │ INSERT INTO       │
  │ from Jira,   │                                     │ timesheet_entries │
  │ Calendar,    │                                     ├───────────────────┤
  │ Teams        │                                     │ UPDATE todo_tasks │
  └──────────────┘                                     │ SET logged=true   │
                                                       └───────────────────┘
```

**Key Behaviors**:
- Tasks accumulate from multiple sources (Jira, Calendar, Teams, user input)
- `external_id` + `source` + `user_id` ensures no duplicates
- `logged_to_timesheet` flag prevents re-logging same work
- `hours_worked_total` allows partial completion (worked 2h of 4h task)

---

#### 3. **timesheet_entries** - Official Work Record
| Column | Purpose | Used By |
|--------|---------|---------|
| `entry_date` | Date of work | Daily filtering |
| `jira_ref` | JIRA ticket reference | Required field (defaults to "GEN-1") |
| `hours` | Hours worked | Utilization calculations |
| `status` | 'draft', 'submitted', 'approved' | Workflow state |
| `source` | How entry was created | Audit trail |

**Usage in AI Flow**:
```
┌────────────────────────────────────────────────────────────────────────────────────┐
│                     timesheet_entries USAGE IN AI FLOW                              │
└────────────────────────────────────────────────────────────────────────────────────┘

         READ                           WRITE                         SUMMARY
           │                              │                              │
           ▼                              ▼                              ▼
    ┌──────────────┐              ┌───────────────┐             ┌───────────────┐
    │retrieve_     │              │log_tasks_to_  │             │ LLM calculates│
    │timesheet()   │              │timesheet()    │             │ utilization   │
    └──────┬───────┘              └───────┬───────┘             └───────┬───────┘
           │                              │                             │
           ▼                              ▼                             ▼
    ┌──────────────────┐          ┌───────────────────┐        ┌───────────────────┐
    │ SELECT * FROM    │          │ INSERT INTO       │        │ total_hours / 8.0 │
    │ timesheet_entries│          │ timesheet_entries │        │                   │
    │ WHERE user_id=?  │          │ (user_id, date,   │        │ < 75% = Under     │
    │ AND entry_date   │          │  jira_ref, desc,  │        │ 75-112% = Good    │
    │ BETWEEN ? AND ?  │          │  hours, source)   │        │ > 112% = Over     │
    └──────────────────┘          └───────────────────┘        └───────────────────┘
```

---

#### 4. **conversation_messages** - Chat History
| Column | Purpose | Used By |
|--------|---------|---------|
| `role` | 'user' or 'assistant' | Context building |
| `content` | Message text | History retrieval |
| `timestamp` | When sent | Ordering |

**Usage in AI Flow**:
```
┌────────────────────────────────────────────────────────────────────────────────────┐
│                   conversation_messages USAGE IN AI FLOW                            │
└────────────────────────────────────────────────────────────────────────────────────┘

    Every Chat Turn
          │
          ▼
    ┌──────────────────────────────────────────────────────────────────────┐
    │  1. INSERT user message                                              │
    │     INSERT INTO conversation_messages (user_id, role='user',         │
    │            content=?, timestamp=NOW())                               │
    │                                                                      │
    │  2. Load last 5 messages for context                                 │
    │     SELECT * FROM conversation_messages                              │
    │     WHERE user_id=?                                                  │
    │     ORDER BY timestamp DESC LIMIT 5                                  │
    │                                                                      │
    │  3. Send to Strands Agent as conversation history                    │
    │     agent(prompt, conversation_history=[...])                        │
    │                                                                      │
    │  4. INSERT assistant response                                        │
    │     INSERT INTO conversation_messages (user_id, role='assistant',    │
    │            content=?, timestamp=NOW())                               │
    └──────────────────────────────────────────────────────────────────────┘
```

---

### Database Changes from LangGraph to Strands Migration

```
┌────────────────────────────────────────────────────────────────────────────────────┐
│                         NO DATABASE SCHEMA CHANGES                                  │
│                                                                                     │
│  The migration from LangGraph to Strands Agents is purely an orchestration          │
│  layer change. The database schema remains EXACTLY THE SAME.                        │
│                                                                                     │
│  BEFORE (LangGraph):                                                                │
│  ┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐              │
│  │ LangGraph Nodes │ ──> │ LangChain Tools │ ──> │   Database      │              │
│  └─────────────────┘     └─────────────────┘     └─────────────────┘              │
│                                                                                     │
│  AFTER (Strands):                                                                   │
│  ┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐              │
│  │ Strands Agent   │ ──> │  Strands Tools  │ ──> │   Database      │              │
│  └─────────────────┘     └─────────────────┘     └─────────────────┘              │
│                                                                                     │
│  Same tables, same queries, same data model.                                        │
│  Only the AI orchestration framework changed.                                       │
└────────────────────────────────────────────────────────────────────────────────────┘
```

### Data Flow Summary

| Action | Tables Read | Tables Written |
|--------|-------------|----------------|
| **User sends message** | conversation_messages | conversation_messages |
| **"What's my work?"** | todo_tasks | - |
| **"Show timesheet"** | timesheet_entries | - |
| **"Get Jira tickets"** | - (external API) | todo_tasks (sync) |
| **"Log my timesheet"** | todo_tasks | timesheet_entries, todo_tasks |
| **"Create task"** | - | todo_tasks |
| **"Delete from timesheet"** | timesheet_entries | timesheet_entries, todo_tasks |
| **"Show KPI progress"** | kpi_* tables | - |

---

## Summary

1. **Architecture**: 3-tier (Frontend → FastAPI Backend → SQLite) with Strands AI agent
2. **AI Flow**: User → JWT Auth → ChatService → Strands Orchestrator → Agent → Tools → Database
3. **Database**: 5 main tables, NO CHANGES from migration - only orchestration layer changed
4. **Key Security**: User ID from JWT (not LLM), confirmation required for all writes
