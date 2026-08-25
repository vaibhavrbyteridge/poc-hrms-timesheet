"""Chat service for conversation management and message processing.

New architecture: Uses todo_tasks table as the agent's memory.
- Loads tasks from DB (not external APIs) on every chat turn
- Single LLM call with structured prompt (tasks + history + message)
- Action executor handles task mutations and timesheet logging
- External API calls happen on schedule via TaskSyncService, not during chat

This replaces the old LangGraph multi-node agent graph approach.
"""

import logging
from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import ConversationMessage
from app.models.todo_task import ToDoTask
from app.schemas.chat import ChatResponse
from app.services.action_executor import ActionExecutor
from app.services.llm_service import call_llm
from app.services.task_scheduler import mark_user_active

logger = logging.getLogger("app.services.chat_service")


class ChatService:
    """Service for managing chat conversations and AI message processing."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def process_message(
        self, user_id: UUID, message: str, source: str
    ) -> ChatResponse:
        """Process a user message: load context, call LLM, execute actions.

        Flow:
        1. Persist user message
        2. Check if first interaction → trigger sync from external sources
        3. Load active tasks from todo_tasks
        4. Load conversation history (last 5)
        5. Call LLM with structured prompt
        6. Execute actions (add/complete/log/refresh)
        7. Return combined response
        """
        # 1. Persist user message
        await self.persist_message(user_id=user_id, role="user", content=message)
        logger.info("Processing message from user=%s: '%s'", user_id, message[:100])

        # 2. Check if user has tasks — if not, trigger first sync
        has_tasks = await self._has_tasks(user_id)
        if not has_tasks:
            await self._trigger_sync(user_id)

        # Mark user as active for hourly scheduler
        mark_user_active(user_id)

        # 3. Load active tasks from todo_tasks
        tasks = await self._load_user_tasks(user_id)

        # 3b. Load today's timesheet entries (so AI knows what's already logged)
        timesheet_entries = await self._load_timesheet_entries(user_id)

        # 3c. Load KPI progress data
        kpi_data = await self._load_kpi_data(user_id)

        # 4. Load conversation history (last 5)
        history = await self.get_history(user_id, limit=5)
        conversation_history = [
            {"role": msg.role, "content": msg.content}
            for msg in history
        ]

        # 5. Call LLM
        try:
            logger.info("Calling LLM with %d tasks, %d timesheet entries, %d history messages, KPI status=%s", 
                       len(tasks), len(timesheet_entries), len(conversation_history), kpi_data.get("status", "N/A"))
            llm_response = await call_llm(message, tasks, conversation_history, timesheet_entries, kpi_data)
            logger.info("LLM response: %d actions, ack='%s'", len(llm_response.get("actions", [])), llm_response.get("acknowledgment", "")[:80])
        except Exception as e:
            logger.error("LLM call failed: %s", e, exc_info=True)
            reply = "I'm having trouble processing your request. Please try again."
            await self.persist_message(user_id=user_id, role="assistant", content=reply)
            return ChatResponse(reply=reply, suggestions=[], follow_up=None)

        # 6. Execute actions and build combined response
        try:
            executor = ActionExecutor(db=self.db, user_id=user_id)
            combined_reply = await executor.execute(llm_response)
        except Exception as e:
            logger.error("Action execution failed: %s", e, exc_info=True)
            # Fall back to just the acknowledgment
            combined_reply = llm_response.get("acknowledgment", "Done.")

        # 7. Persist assistant response and return
        logger.info("Final response for user=%s (%d chars)", user_id, len(combined_reply))
        await self.persist_message(user_id=user_id, role="assistant", content=combined_reply)

        return ChatResponse(reply=combined_reply, suggestions=[], follow_up=None)

    async def _has_tasks(self, user_id: UUID) -> bool:
        """Check if the user has any tasks in todo_tasks (synced before)."""
        stmt = select(ToDoTask.id).where(ToDoTask.user_id == user_id).limit(1)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def _trigger_sync(self, user_id: UUID):
        """Trigger initial task sync from external sources for a user."""
        try:
            from app.services.task_sync_service import TaskSyncService

            sync_service = TaskSyncService(self.db)
            result = await sync_service.sync_user_tasks(user_id)
            logger.info(
                "Initial sync for user=%s: %d new tasks",
                user_id,
                result.get("new", 0),
            )
        except Exception as e:
            logger.warning("Initial sync failed for user=%s: %s", user_id, e)

    async def _load_user_tasks(self, user_id: UUID) -> list[dict]:
        """Load active and recently completed tasks for the user."""
        stmt = (
            select(ToDoTask)
            .where(
                and_(
                    ToDoTask.user_id == user_id,
                    ToDoTask.status.in_(["active", "completed"]),
                )
            )
            .order_by(ToDoTask.created_at.desc())
            .limit(50)  # Cap to avoid huge prompts
        )
        result = await self.db.execute(stmt)
        tasks = result.scalars().all()
        return [task.to_dict() for task in tasks]

    async def _load_timesheet_entries(self, user_id: UUID) -> list[dict]:
        """Load today's timesheet entries so the AI knows what's already logged."""
        from datetime import date as date_type
        from app.models.timesheet import TimesheetEntry

        today = date_type.today()
        stmt = (
            select(TimesheetEntry)
            .where(
                and_(
                    TimesheetEntry.user_id == user_id,
                    TimesheetEntry.entry_date == today,
                )
            )
            .order_by(TimesheetEntry.created_at.desc())
        )
        result = await self.db.execute(stmt)
        entries = result.scalars().all()
        return [
            {
                "id": str(e.id),
                "jira_ref": e.jira_ref,
                "description": e.description,
                "hours": float(e.hours),
                "status": e.status,
                "source": e.source,
            }
            for e in entries
        ]

    async def get_history(
        self, user_id: UUID, limit: int = 5
    ) -> list[ConversationMessage]:
        """Retrieve recent conversation history for a user."""
        effective_limit = min(limit, 20)

        stmt = (
            select(ConversationMessage)
            .where(ConversationMessage.user_id == user_id)
            .order_by(ConversationMessage.timestamp.desc())
            .limit(effective_limit)
        )

        result = await self.db.execute(stmt)
        messages = list(result.scalars().all())
        messages.reverse()  # Chronological order
        return messages

    async def persist_message(
        self, user_id: UUID, role: str, content: str
    ) -> None:
        """Persist a single message to the conversation history."""
        message = ConversationMessage(
            user_id=user_id,
            role=role,
            content=content,
            timestamp=datetime.utcnow(),
        )
        self.db.add(message)
        await self.db.flush()

    async def _load_kpi_data(self, user_id: UUID) -> dict:
        """Load KPI/KRA progress data for the user.
        
        Returns a dict with KPI progress including:
        - has_active_quarter: Whether there's an active KPI quarter
        - quarter_name: Name of the quarter (e.g., "Q3 2026")
        - total_kpis: Total number of KPIs
        - completed_kpis: Number of completed KPIs
        - mandatory_total: Total mandatory KPIs
        - mandatory_completed: Completed mandatory KPIs
        - days_remaining: Days left in the quarter
        - incomplete_mandatory: List of incomplete mandatory KPI titles
        - incomplete_optional: List of incomplete optional KPI titles
        - progress_percentage: Overall progress percentage
        - status: Overall status (On Track, At Risk, Behind)
        """
        try:
            from app.agent.tools.retrieve_kpi_data import retrieve_kpi_data
            kpi_data = await retrieve_kpi_data(str(user_id))
            return kpi_data
        except Exception as e:
            logger.warning("Failed to load KPI data for user=%s: %s", user_id, e)
            return {
                "has_active_quarter": False,
                "error": str(e),
            }
