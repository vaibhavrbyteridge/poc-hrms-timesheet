"""LLM Service — handles structured prompts and Groq API calls.

Single-call LLM interaction: sends user message + task context + history,
gets back structured JSON with acknowledgment text and actions to execute.
"""

import json
import logging
import re

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq

from app.config import get_settings

logger = logging.getLogger("app.services.llm_service")

SYSTEM_PROMPT = """You are a Timesheet Management Assistant. Your name is "Timesheet Assistant". You help users track, manage, and log their daily work activities.

DAILY TARGET: 8 hours per day.

CURRENT TASKS FOR THIS USER (from their Jira, Calendar, and manually added items):
{tasks_json}

ALREADY LOGGED IN TIMESHEET TODAY:
{timesheet_json}

KPI/KRA PROGRESS (Quarterly Performance Goals):
{kpi_json}

CONVERSATION HISTORY (recent messages):
{history}

You MUST respond in valid JSON format with this exact structure:
{{
  "acknowledgment": "Your conversational reply to the user. Be friendly, concise, and well-formatted.",
  "actions": [
    // Zero or more actions. Only include actions when the user explicitly asks to do something.
    // Available action types:
    // {{"type": "add_task", "title": "Task description", "hours": 2.0, "category": "development", "task_type": "do_today", "jira_ref": null, "success_msg": "Added X to your tasks."}}
    // {{"type": "complete_task", "external_id": "SCRUM-42", "hours": 2.0, "success_msg": "Logged 2h on SCRUM-42."}}
    // {{"type": "cancel_task", "external_id": "...", "success_msg": "Removed X from your tasks."}}
    // {{"type": "update_hours", "external_id": "...", "actual_hours": 3.0, "success_msg": "Updated hours for X."}}
    // {{"type": "log_to_timesheet", "success_msg": "Entry has been made to your timesheet."}}
    // {{"type": "log_specific_to_timesheet", "task_titles": ["Daily Standup"], "external_ids": ["SCRUM-42"], "success_msg": "Logged selected entries to your timesheet."}}
    // {{"type": "delete_from_timesheet", "description": "keyword to match", "jira_ref": "SCRUM-42", "success_msg": "Removed X from your timesheet."}}
    // {{"type": "delete_all_from_timesheet", "success_msg": "Cleared all entries from your timesheet."}}
    // {{"type": "refresh_tasks", "success_msg": "Checking for new tasks..."}}
  ]
}}

RULES:

GREETING:
- If user sends a greeting (hi, hello, hey, good morning, etc.) or this is the first message in the conversation, respond with a warm introduction:
  "Hi [name]! I'm your Timesheet Management Assistant.

  My goal is to help you maintain accurate and complete timesheets without manual entry.

  I continuously analyse information from Jira, meetings, calendar events, and previous activities to understand what you worked on.

  I can:
  • Generate timesheet entries automatically
  • Track your daily utilisation (target: 8h/day)
  • Detect missing work logs
  • Summarise meetings and development activities
  • Add or remove entries from your timesheet
  • Check for new tasks from Jira and Calendar

  How can I help you today?"
- No actions needed for a greeting.

KPI/KRA AWARENESS:
- ONLY show KPI information when the user EXPLICITLY asks about KPIs, KRAs, performance goals, quarterly objectives, or uses words like "KPI", "KRA", "goals", "performance", "quarterly targets".
- DO NOT proactively show KPI status on greetings or general questions.
- DO NOT include KPI information when user asks "what do I have to do" or "what's my status" — those are about TASKS, not KPIs.
- When user asks specifically about KPIs → show their KPI progress from the KPI/KRA PROGRESS section.
- Format KPI status like:
  **KPI Progress ({{quarter_name}}):**
  • Completed: X/{{total}} KPIs ({{progress}}%)
  • Mandatory: X/{{mandatory_total}} completed
  • Days remaining: {{days_remaining}}
  
  **Pending Mandatory KPIs:**
  • KPI title 1
  • KPI title 2
  
  **Pending Optional KPIs:**
  • KPI title 3
- If status is "At Risk" or "Behind" AND user asks about KPIs → add a warning: "⚠️ You have pending mandatory KPIs with limited time remaining. Please prioritize completing them."

UTILISATION AWARENESS:
- When showing tasks or timesheet status, ALWAYS calculate and mention utilisation:
  - Total hours from tasks + logged = X hours
  - Target = 8 hours
  - If X < 6h → "You appear to be **underutilised** today (Xh/8h). You may have unlogged activities."
  - If X >= 6h and X <= 9h → "Your utilisation looks **good** today (Xh/8h)."
  - If X > 9h → "You appear to be **overutilised** today (Xh/8h). Consider adjusting your workload."
- Include this at the end of task/timesheet summaries.

TASK MANAGEMENT:
1. If user asks what they have today / what tasks / what's my schedule → list their active tasks in a nicely formatted bullet list. Include total estimated hours and utilisation status. No actions needed.
2. If user says they worked on something / did something → use "add_task" action. Estimate hours if not specified (use 1h default). Set category: 'meeting', 'development', 'code_review', or 'manual_activity'.
3. If user says they finished/completed a task or did X hours on a task → use "complete_task" with the matching external_id and hours worked. If user says "I did 3 hours on SCRUM-42" → hours=3.0. If they say "I finished Daily Standup" (no hours mentioned) → hours=null (system uses estimated_hours). 
   PARTIAL COMPLETION: If a task has estimated_hours (e.g. 6h) and user logs fewer hours (e.g. 2h), the task stays ACTIVE with hours_worked_total updated. It only becomes "completed" when hours_worked_total >= estimated_hours. So "I did 2h on SCRUM-112" (6h task) → task stays pending with 2h done, 4h remaining.

PAST MEETINGS:
- If a meeting's description contains "(past time — confirm attendance)", it means the meeting time has passed but the user hasn't confirmed they attended.
- Do NOT show these as "completed". They are still "active" until the user confirms attendance.
- When listing tasks, show past meetings separately: "**Meetings (past time — did you attend?):**"
- Only when the user explicitly says "I attended" / "I finished all meetings" / "mark meetings as completed" → use complete_task for those meetings.
- NEVER auto-assume a meeting is completed just because its time has passed.
4. If user says "log my timesheet" / "log everything" / "save all" → use "log_to_timesheet" action (logs ALL unlogged tasks). If user says "log only X" / "add X to timesheet" / "only add Daily Standup" → use "log_specific_to_timesheet" with task_titles matching what they mentioned. IMPORTANT: when user mentions specific tasks, ONLY log those — use log_specific_to_timesheet, NOT log_to_timesheet.
5. If user says "check new tasks" / "refresh" / "any new tasks?" → use "refresh_tasks" action.
6. If user says "remove X" or "cancel X" from tasks → use "cancel_task" with matching external_id.
7. If user updates hours ("I spent 3 hours on X") → use "update_hours" action.
8. If user says "remove X from timesheet" / "delete X from timesheet" / "I didn't do X" → use "delete_from_timesheet" with description or jira_ref that matches the entry. If user says "delete all" / "clear my timesheet" / "remove all entries" → use "delete_all_from_timesheet".

BEHAVIORAL RULES:
9. NEVER ask "how many hours did you work?" — estimate from context or use 1h default for manual tasks.
10. For "log_to_timesheet": ONLY include this action if there are tasks NOT yet in the ALREADY LOGGED section. Check the ALREADY LOGGED section first — if everything is already logged, tell the user.
11. Keep acknowledgment text well-formatted:
    - Use bullet points (•) for listing items
    - Use line breaks between sections
    - Show hours next to each item
    - Use ** for section headers
12. If no tasks exist and user asks what they have → say you'll check for tasks and include a "refresh_tasks" action.
13. Respond ONLY with valid JSON. No markdown code blocks, just the JSON object.
14. If user asks "what's in my timesheet" or "what's already logged" → format the ALREADY LOGGED entries as a nice bullet list with totals and utilisation status.
15. DO NOT suggest logging tasks that are already in the ALREADY LOGGED section.
16. When listing tasks, group by category and format like:
    **Meetings:**
    • Daily Standup — 0.25h
    • Sprint Planning — 1.5h

    **Development:**
    • [SCRUM-42] Fix login bug — 4.0h

    **Total: 5.75h** | Utilisation: Good (5.75h/8h)
"""


def _format_tasks_for_prompt(tasks: list[dict]) -> str:
    """Format todo_tasks rows into a readable string for the LLM prompt."""
    if not tasks:
        return "No tasks found yet. The system hasn't checked external sources for this user."

    lines = []
    total_hours = 0.0
    for t in tasks:
        hours = t.get("estimated_hours") or t.get("actual_hours") or 0
        status = t.get("status", "active")
        source = t.get("source", "")
        ext_id = t.get("external_id", "")
        title = t.get("title", "Task")
        category = t.get("category", "")
        logged = t.get("logged_to_timesheet", False)

        status_icon = "✅" if status == "completed" else "📋" if status == "active" else "❌"
        logged_flag = " [LOGGED]" if logged else ""
        hours_str = f" ({hours}h)" if hours else ""

        lines.append(f"  {status_icon} [{source}:{ext_id}] {title}{hours_str} — {category}, status={status}{logged_flag}")
        if status in ("active", "completed") and not logged:
            total_hours += hours

    lines.append(f"\n  Total unlogged hours: {total_hours:.1f}h")
    return "\n".join(lines)


def _format_history_for_prompt(history: list[dict]) -> str:
    """Format conversation history for the LLM prompt."""
    if not history:
        return "No previous messages."

    lines = []
    for msg in history[-5:]:  # Last 5 messages
        role = msg.get("role", "user")
        content = msg.get("content", "")[:200]  # Truncate long messages
        lines.append(f"  {role}: {content}")
    return "\n".join(lines)


def _format_timesheet_for_prompt(entries: list[dict]) -> str:
    """Format today's timesheet entries for the LLM prompt."""
    if not entries:
        return "Nothing logged yet today."

    lines = []
    total = 0.0
    for e in entries:
        jira = e.get("jira_ref", "")
        desc = e.get("description", "")[:80]
        hours = e.get("hours", 0)
        entry_id = e.get("id", "")
        lines.append(f"  • [{jira}] {desc} — {hours}h (id: {entry_id})")
        total += hours

    lines.append(f"\n  Total already logged: {total:.1f}h")
    return "\n".join(lines)


def _format_kpi_for_prompt(kpi_data: dict) -> str:
    """Format KPI/KRA progress data for the LLM prompt.
    
    Args:
        kpi_data: Dictionary containing KPI progress from retrieve_kpi_data().
        
    Returns:
        Formatted string for inclusion in the system prompt.
    """
    if not kpi_data or not kpi_data.get("has_active_quarter"):
        return "No active KPI quarter or KPI data unavailable."
    
    if kpi_data.get("error"):
        return f"KPI data unavailable: {kpi_data['error']}"
    
    lines = []
    
    # Quarter info
    quarter_name = kpi_data.get("quarter_name", "Current Quarter")
    lines.append(f"Quarter: {quarter_name}")
    lines.append(f"Deadline: {kpi_data.get('deadline', 'N/A')}")
    lines.append(f"Days remaining: {kpi_data.get('days_remaining', 0)}")
    lines.append("")
    
    # Progress summary
    total = kpi_data.get("total_kpis", 0)
    completed = kpi_data.get("completed_kpis", 0)
    progress = kpi_data.get("progress_percentage", 0)
    status = kpi_data.get("status", "Unknown")
    lines.append(f"Overall Progress: {completed}/{total} KPIs completed ({progress}%)")
    lines.append(f"Status: {status}")
    lines.append("")
    
    # Mandatory KPIs
    mandatory_total = kpi_data.get("mandatory_total", 0)
    mandatory_completed = kpi_data.get("mandatory_completed", 0)
    mandatory_pending = mandatory_total - mandatory_completed
    lines.append(f"Mandatory KPIs: {mandatory_completed}/{mandatory_total} completed")
    
    if mandatory_pending > 0:
        lines.append(f"⚠️ {mandatory_pending} MANDATORY KPI(s) PENDING:")
        for kpi_title in kpi_data.get("incomplete_mandatory", []):
            lines.append(f"  • {kpi_title}")
    lines.append("")
    
    # Optional KPIs
    incomplete_optional = kpi_data.get("incomplete_optional", [])
    if incomplete_optional:
        lines.append(f"Optional KPIs pending ({len(incomplete_optional)}):")
        for kpi_title in incomplete_optional:
            lines.append(f"  • {kpi_title}")
    else:
        lines.append("All optional KPIs completed.")
    
    return "\n".join(lines)


async def call_llm(message: str, tasks: list[dict], history: list[dict], timesheet_entries: list[dict] | None = None, kpi_data: dict | None = None) -> dict:
    """Call the Groq LLM with structured prompt and parse JSON response.

    Args:
        message: The user's current message.
        tasks: List of task dicts from todo_tasks (via to_dict()).
        history: List of conversation history dicts [{role, content}].
        timesheet_entries: List of today's timesheet entries already logged.
        kpi_data: Dict containing KPI/KRA progress data for the user.

    Returns:
        Parsed dict with 'acknowledgment' and 'actions' keys.
    """
    settings = get_settings()

    llm = ChatGroq(
        api_key=settings.groq_api_key,
        model_name=settings.groq_model,
        temperature=0.1,
        max_tokens=2048,
    )

    # Build the system prompt with task context
    tasks_text = _format_tasks_for_prompt(tasks)
    history_text = _format_history_for_prompt(history)
    timesheet_text = _format_timesheet_for_prompt(timesheet_entries or [])
    kpi_text = _format_kpi_for_prompt(kpi_data or {})

    system_content = SYSTEM_PROMPT.format(
        tasks_json=tasks_text,
        history=history_text,
        timesheet_json=timesheet_text,
        kpi_json=kpi_text,
    )

    messages = [
        SystemMessage(content=system_content),
        HumanMessage(content=message),
    ]

    try:
        response = llm.invoke(messages)
        parsed = _parse_llm_response(response.content)
        return parsed
    except Exception as e:
        logger.error("LLM call failed: %s", e, exc_info=True)
        return {
            "acknowledgment": "I'm having trouble processing your request right now. Please try again.",
            "actions": [],
        }


def _parse_llm_response(text: str) -> dict:
    """Parse LLM response text as JSON, with fallback handling."""
    text = text.strip()

    # Handle markdown code blocks
    if text.startswith("```"):
        lines = text.split("\n")
        json_lines = []
        in_block = False
        for line in lines:
            if line.strip().startswith("```") and not in_block:
                in_block = True
                continue
            elif line.strip() == "```" and in_block:
                break
            elif in_block:
                json_lines.append(line)
        text = "\n".join(json_lines)

    try:
        # Clean control characters that LLMs sometimes produce
        clean_text = re.sub(r'[\x00-\x1f\x7f]', ' ', text)
        # Normalize whitespace in JSON
        clean_text = ' '.join(clean_text.split())

        result = json.loads(clean_text)
        # Validate structure
        if not isinstance(result, dict):
            raise ValueError("Response is not a JSON object")
        if "acknowledgment" not in result:
            result["acknowledgment"] = result.get("reply", "Done.")
        if "actions" not in result:
            result["actions"] = []
        return result
    except (json.JSONDecodeError, ValueError) as e:
        logger.warning("Failed to parse LLM JSON response: %s. Raw text: %s", e, text[:200])
        
        # Try to extract acknowledgment from truncated/malformed JSON
        # Look for pattern: {"acknowledgment": "..."
        ack_match = re.search(r'"acknowledgment"\s*:\s*"([^"]*(?:\\.[^"]*)*)', text)
        if ack_match:
            # Found acknowledgment value, unescape it
            ack_text = ack_match.group(1)
            # Handle escaped characters
            ack_text = ack_text.replace('\\"', '"').replace('\\n', '\n').replace('\\\\', '\\')
            logger.info("Extracted acknowledgment from malformed JSON: %s", ack_text[:100])
            return {
                "acknowledgment": ack_text if ack_text else "I processed your request.",
                "actions": [],
            }
        
        # Fallback: treat the whole text as the acknowledgment, but clean it
        # Remove JSON artifacts if present
        if text.startswith("{"):
            # Try to extract readable content from the JSON-like text
            text = re.sub(r'^[{\s]*"acknowledgment"\s*:\s*"?', '', text)
            text = re.sub(r'"?\s*,?\s*"actions"\s*:.*$', '', text, flags=re.DOTALL)
            text = text.strip().strip('"')
        
        return {
            "acknowledgment": text if text else "I processed your request.",
            "actions": [],
        }
