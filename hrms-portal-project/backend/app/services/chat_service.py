"""Chat service for conversation management and message processing.

Architecture: Uses Strands Agents for AI orchestration.
- Strands Agent autonomously decides which tools to call
- Tools are thin wrappers around existing services
- Write operations require explicit user confirmation
- Conversation history is persisted in the database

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
from app.services.task_scheduler import mark_user_active

logger = logging.getLogger("app.services.chat_service")


class ChatService:
    """Service for managing chat conversations and AI message processing."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def process_message(
        self, user_id: UUID, message: str, source: str
    ) -> ChatResponse:
        """Process a user message using the Strands orchestrator.

        Flow:
        1. Persist user message
        2. Check if first interaction → trigger sync from external sources
        3. Load conversation history for context
        4. Invoke Strands orchestrator
        5. Persist and return response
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

        # 3. Load conversation history for context
        # Need enough history for confirmation flow to work (assistant proposal + confirm)
        history = await self.get_history(user_id, limit=10)
        conversation_history = [
            {"role": msg.role, "content": msg.content}
            for msg in history
        ]

        # 4. Invoke Strands orchestrator
        try:
            from app.agent.strands.orchestrator import get_orchestrator
            
            orchestrator = get_orchestrator()
            result = await orchestrator.process_message(
                user_id=user_id,
                message=message,
                conversation_history=conversation_history,
            )
            
            combined_reply = result.reply
            logger.info(
                "Strands orchestrator response for user=%s (%d chars)",
                user_id, len(combined_reply)
            )
            
        except Exception as e:
            logger.error("Strands orchestrator failed: %s", e, exc_info=True)
            combined_reply = "I'm having trouble processing your request. Please try again."

        # 5. Persist assistant response and return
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
