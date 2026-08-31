"""Strands Agents-based AI orchestration for the HRMS Timesheet Assistant.

This module replaces the previous LangGraph-based orchestration with a simpler,
more powerful Strands Agents architecture where the LLM autonomously decides
which tools to call based on the user's request.

Key components:
- orchestrator.py: Main Strands Agent configuration and invocation
- prompts.py: System prompt for the agent
- context.py: Secure user context injection
- confirmation.py: Pending action management for write operations
- tools/: Thin tool wrappers around existing services
"""

from app.agent.strands.orchestrator import TimesheetOrchestrator, get_orchestrator
from app.agent.strands.context import UserContext, UserContextManager, run_async

__all__ = [
    "TimesheetOrchestrator",
    "get_orchestrator",
    "UserContext",
    "UserContextManager",
    "run_async",
]
