"""Strands Agent Orchestrator for the HRMS Timesheet Assistant.

This is the main entry point for the Strands-based AI orchestration.
It creates and configures the Strands Agent, handles conversation flow,
and relies on the LLM to handle confirmation flow via conversation history.
"""

import logging
from dataclasses import dataclass
from datetime import date
from typing import Any, Dict, List, Optional
from uuid import UUID

from app.agent.strands.context import UserContext, UserContextManager, get_user_context
from app.agent.strands.prompts import SYSTEM_PROMPT

logger = logging.getLogger("app.agent.strands.orchestrator")


@dataclass
class OrchestratorResponse:
    """Response from the orchestrator."""
    reply: str
    suggestions: List[str]
    follow_up: Optional[str] = None
    pending_confirmation: bool = False


class TimesheetOrchestrator:
    """Main orchestrator for the Strands-based Timesheet Assistant.
    
    This class manages:
    - Agent initialization and configuration
    - Conversation flow including confirmation handling
    - Tool registration and execution
    - User context injection
    """
    
    def __init__(self):
        # A fresh Agent is built per request (see _build_agent) for per-user
        # state isolation; only the stateless model client is cached.
        self._model = None
        
    def _get_model(self):
        """Lazy initialization of the LiteLLM model for Groq."""
        if self._model is None:
            from strands.models.litellm import LiteLLMModel
            from app.config import get_settings
            
            settings = get_settings()
            
            # LiteLLM requires provider prefix for routing
            # Groq models need "groq/" prefix to route to Groq API
            model_id = settings.groq_model
            if not model_id.startswith("groq/"):
                model_id = f"groq/{model_id}"
            
            self._model = LiteLLMModel(
                client_args={
                    "api_key": settings.groq_api_key,
                },
                model_id=model_id,
                params={
                    "max_tokens": 2048,
                    "temperature": 0.1,
                },
            )
        return self._model
    
    def _build_agent(self):
        """Create a FRESH Strands Agent for a single request.

        A new agent per request keeps conversation state isolated per
        authenticated user and prevents cross-user context bleed. The model
        object is a stateless client and is safely reused across agents.
        Conversational continuity comes solely from the DB history we inject
        into the prompt — the agent itself starts with no internal history,
        so history is never double-fed.
        """
        from strands import Agent
        from app.agent.strands.tools import ALL_TOOLS

        return Agent(
            model=self._get_model(),
            tools=ALL_TOOLS,
            system_prompt=SYSTEM_PROMPT,
        )
    
    async def process_message(
        self,
        user_id: UUID,
        message: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        target_date: Optional[date] = None,
    ) -> OrchestratorResponse:
        """Process a user message and return the agent's response.
        
        This method:
        1. Sets up the secure user context
        2. Invokes the Strands agent with the message and conversation history
        3. Returns the formatted response
        
        The agent handles confirmation flow internally by looking at conversation
        history to determine if a user's "yes" is confirming a previous proposal.
        
        Args:
            user_id: The authenticated user's UUID
            message: The user's message
            conversation_history: Previous messages for context
            target_date: The date being operated on (defaults to today)
            
        Returns:
            OrchestratorResponse with the agent's reply
        """
        logger.info(
            "Processing message for user=%s: '%s'",
            user_id, message[:100]
        )
        
        # Set up secure user context
        async with UserContextManager(user_id, target_date):
            try:
                # Invoke the agent with conversation history for context
                # The agent will use history to understand confirmation responses
                return await self._invoke_agent(message, conversation_history)
                
            except Exception as e:
                logger.error(
                    "Error processing message for user=%s: %s",
                    user_id, e, exc_info=True
                )
                return OrchestratorResponse(
                    reply="I'm having trouble processing your request. Please try again.",
                    suggestions=[],
                )
    
    async def _invoke_agent(
        self,
        message: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> OrchestratorResponse:
        """Invoke the Strands agent with a message.
        
        The Strands agent's __call__ is synchronous and blocks. We run it
        in a thread pool so the asyncio event loop stays responsive and
        timeouts can fire properly.
        
        Args:
            message: The user's message
            conversation_history: Previous messages for context
            
        Returns:
            OrchestratorResponse with the agent's reply
        """
        import asyncio
        import concurrent.futures
        
        # Fresh agent per request — isolated state, no cross-user/history bleed.
        agent = self._build_agent()
        
        # Build the prompt with conversation history if available.
        # The fresh agent has no internal history, so this DB-sourced history is
        # the single (non-duplicated) source of conversational continuity.
        prompt = message
        if conversation_history:
            # Include a few recent turns for follow-up context ("that", "which one").
            history_text = self._format_history(conversation_history[-6:])
            if history_text:
                prompt = (
                    f"Recent conversation (for context only):\n{history_text}\n\n"
                    f"Now respond to the user's latest message: {message}"
                )
        
        # Capture user context to propagate to the agent thread
        from app.agent.strands.context import _user_context, set_user_context
        current_ctx = _user_context.get()

        def run_agent_with_context():
            """Run agent in thread with propagated user context."""
            if current_ctx is not None:
                set_user_context(current_ctx)
            return agent(prompt)

        # Run the synchronous agent in a thread pool so we don't block the event
        # loop. Groq occasionally rejects a tool call with a transient
        # "tool_use_failed" error (the model emitted malformed tool arguments);
        # LiteLLM surfaces this as a ValueError like
        # "invalid literal for int() with base 10: 'tool_use_failed'".
        # These almost always succeed on a second attempt, so we retry once
        # with a fresh agent before giving up — and never leak the raw internal
        # error string to the user.
        loop = asyncio.get_running_loop()
        max_attempts = 2
        last_error: Optional[Exception] = None

        for attempt in range(1, max_attempts + 1):
            try:
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    result = await loop.run_in_executor(pool, run_agent_with_context)

                response_text = self._extract_text_from_result(result)
                logger.info("Agent response generated (%d chars)", len(response_text))
                return OrchestratorResponse(reply=response_text, suggestions=[])

            except Exception as e:  # noqa: BLE001 - we classify below
                last_error = e
                if self._is_transient_tool_error(e) and attempt < max_attempts:
                    logger.warning(
                        "Transient tool-call failure (attempt %d/%d): %s — retrying with a fresh agent.",
                        attempt, max_attempts, e,
                    )
                    # Rebuild the agent so the retry starts from a clean state.
                    agent = self._build_agent()
                    continue
                break

        logger.error("Agent invocation failed: %s", last_error, exc_info=True)
        if self._is_transient_tool_error(last_error):
            return OrchestratorResponse(
                reply=(
                    "Sorry, I had trouble reading that just now. Could you ask me "
                    "again? For example: \"what's on my timesheet today?\""
                ),
                suggestions=[],
            )
        return OrchestratorResponse(
            reply="I'm having trouble processing your request right now. Please try again.",
            suggestions=[],
        )

    @staticmethod
    def _is_transient_tool_error(error: Optional[Exception]) -> bool:
        """Detect Groq/LiteLLM transient tool-call failures.

        When Groq can't validate a tool call it returns a `tool_use_failed`
        error; LiteLLM's error handling can turn that into a ValueError such as
        "invalid literal for int() with base 10: 'tool_use_failed'". Retrying
        with a fresh agent usually clears it.
        """
        if error is None:
            return False
        text = str(error).lower()
        return "tool_use_failed" in text or "invalid literal for int()" in text
    
    def _extract_text_from_result(self, result) -> str:
        """Extract plain text from Strands agent result.
        
        Strands agent can return different result formats:
        - result.message with content list containing text blocks
        - result.message as a string
        - result itself as a string
        """
        try:
            # Try to get the message attribute
            if hasattr(result, 'message'):
                message = result.message
                
                # If message has a 'content' attribute (list of content blocks)
                if hasattr(message, 'content'):
                    content = message.content
                    if isinstance(content, list):
                        # Extract text from content blocks
                        text_parts = []
                        for block in content:
                            if isinstance(block, dict):
                                # Handle {'text': '...'} format
                                if 'text' in block:
                                    text_parts.append(block['text'])
                                # Skip reasoning content blocks
                                elif 'reasoningContent' in block:
                                    continue
                            elif isinstance(block, str):
                                text_parts.append(block)
                            elif hasattr(block, 'text'):
                                text_parts.append(block.text)
                        if text_parts:
                            return '\n'.join(text_parts)
                    elif isinstance(content, str):
                        return content
                
                # If message is a dict with 'content' key
                if isinstance(message, dict):
                    if 'content' in message:
                        content = message['content']
                        if isinstance(content, list):
                            text_parts = []
                            for block in content:
                                if isinstance(block, dict) and 'text' in block:
                                    text_parts.append(block['text'])
                            if text_parts:
                                return '\n'.join(text_parts)
                        elif isinstance(content, str):
                            return content
                
                # If message is a string
                if isinstance(message, str):
                    return message
            
            # Fallback: convert to string but try to clean it up
            result_str = str(result)
            
            # If it looks like a dict/object representation, try to parse it
            if result_str.startswith('{') or result_str.startswith("{'"):
                import ast
                try:
                    parsed = ast.literal_eval(result_str)
                    if isinstance(parsed, dict) and 'content' in parsed:
                        content = parsed['content']
                        if isinstance(content, list):
                            for block in content:
                                if isinstance(block, dict) and 'text' in block:
                                    return block['text']
                except:
                    pass
            
            return result_str
            
        except Exception as e:
            logger.warning("Failed to extract text from result: %s", e)
            return str(result)
    
    def _format_history(self, history: List[Dict[str, str]]) -> str:
        """Format conversation history for the agent prompt.
        
        Includes enough content for the LLM to understand what was
        previously proposed (for confirmation flow).
        """
        if not history:
            return ""
        
        lines = []
        for msg in history:
            role = msg.get("role", "user")
            content = msg.get("content", "")[:500]  # Allow more content for context
            lines.append(f"{role}: {content}")
        
        return "\n".join(lines)


# Global singleton orchestrator
_orchestrator: Optional[TimesheetOrchestrator] = None


def get_orchestrator() -> TimesheetOrchestrator:
    """Get the global TimesheetOrchestrator instance."""
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = TimesheetOrchestrator()
    return _orchestrator
