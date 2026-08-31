"""Secure user context management for Strands tools.

This module provides a mechanism to securely inject authenticated user context
into Strands tools WITHOUT allowing the LLM to manipulate user identity.

The UserContext is set by the FastAPI layer from the authenticated session
and is accessed by tools via a context variable, ensuring the LLM cannot
arbitrarily access another user's data.
"""

import asyncio
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import date
from typing import Awaitable, Optional, TypeVar
from uuid import UUID

T = TypeVar("T")

# Context variable for the current request's user context
_user_context: ContextVar[Optional["UserContext"]] = ContextVar(
    "user_context", default=None
)


@dataclass
class UserContext:
    """Authenticated user context for the current request.
    
    This context is set by the backend from the authenticated session
    and provides trusted user information to all tools.
    
    Attributes:
        user_id: The authenticated user's UUID
        target_date: The date being operated on (defaults to today)
        session_id: Optional session identifier for conversation continuity
    """
    user_id: UUID
    target_date: date
    session_id: Optional[str] = None
    
    @classmethod
    def create(
        cls,
        user_id: UUID,
        target_date: Optional[date] = None,
        session_id: Optional[str] = None,
    ) -> "UserContext":
        """Create a new UserContext with sensible defaults."""
        return cls(
            user_id=user_id,
            target_date=target_date or date.today(),
            session_id=session_id,
        )


def set_user_context(context: UserContext) -> None:
    """Set the user context for the current request.
    
    Called by the FastAPI layer after authentication to establish
    the trusted user context for all subsequent tool calls.
    """
    _user_context.set(context)


def get_user_context() -> UserContext:
    """Get the current user context.
    
    Returns:
        The UserContext for the current request.
        
    Raises:
        RuntimeError: If no user context has been set (authentication required).
    """
    context = _user_context.get()
    if context is None:
        raise RuntimeError(
            "No user context available. Ensure authentication middleware "
            "has set the user context before invoking the agent."
        )
    return context


def clear_user_context() -> None:
    """Clear the user context after request completion."""
    _user_context.set(None)


class UserContextManager:
    """Context manager for user context lifecycle.
    
    Usage:
        async with UserContextManager(user_id, target_date):
            result = await orchestrator.process_message(message)
    """
    
    def __init__(
        self,
        user_id: UUID,
        target_date: Optional[date] = None,
        session_id: Optional[str] = None,
    ):
        self.context = UserContext.create(
            user_id=user_id,
            target_date=target_date,
            session_id=session_id,
        )
        
    def __enter__(self) -> UserContext:
        set_user_context(self.context)
        return self.context
        
    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        clear_user_context()
        
    async def __aenter__(self) -> UserContext:
        set_user_context(self.context)
        return self.context
        
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        clear_user_context()


import threading

# Thread-local storage for a persistent event loop in agent threads
_thread_local = threading.local()


def _get_thread_loop() -> asyncio.AbstractEventLoop:
    """Get or create a persistent event loop for the current thread.
    
    This ensures that all async operations within the same agent thread
    reuse the same event loop. This is critical for aiomysql/MySQL because
    connection pools are bound to the event loop they were created on.
    """
    loop = getattr(_thread_local, 'loop', None)
    if loop is None or loop.is_closed():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        _thread_local.loop = loop
    return loop


def run_async(coro: Awaitable[T]) -> T:
    """Run an async function from a synchronous context.
    
    This handles the complexity of running async code from Strands tools,
    which are synchronous but need to call async database functions.
    
    Uses a persistent event loop per thread to avoid MySQL connection pool
    issues (aiomysql connections are bound to the event loop they're created on).
    """
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        # No running loop — use the thread's persistent event loop
        loop = _get_thread_loop()
        return loop.run_until_complete(coro)
    
    # There IS a running loop — we need to run in a separate thread
    # This shouldn't normally happen with our orchestrator design, but
    # handle it as a fallback
    current_context = _user_context.get()
    import concurrent.futures
    
    def run_in_thread_loop():
        """Run the coroutine using a persistent loop in a new thread."""
        if current_context is not None:
            _user_context.set(current_context)
        thread_loop = _get_thread_loop()
        return thread_loop.run_until_complete(coro)
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(run_in_thread_loop)
        return future.result(timeout=60)
