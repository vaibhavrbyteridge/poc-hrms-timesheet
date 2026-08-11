"""Autonomous pipeline sub-graph for the AI timesheet assistant.

This module defines the LangGraph sub-graph that orchestrates the multi-agent
pipeline for autonomous timesheet management. When the intent classifier
detects a `summarise_day` intent, the main graph routes into this sub-graph.

Pipeline flow:
  planner_agent → data_collection (parallel: jira, calendar, teams)
  → reasoning_agent → compliance_agent
  → conditional: complete? → response_generator → END
                   gap > 0? → END (response already set by compliance_agent)

Follow-up handling (when user responds after a gap question):
  parse_follow_up_response → compliance_agent → conditional routing

Approval routing (handled by main graph — task 10.2):
  Approve → submission_agent
  Edit → follow-up loop
  Reject/Cancel → END

Requirements:
- 9.1: Orchestrate agent sequence with parallel data collection
- 9.3: Replace summarise_day node with the new multi-agent pipeline
- 9.4: Sub-agents communicate through shared AgentState
- 9.5: Sub-agent errors are isolated and logged; pipeline continues
"""

import asyncio
import logging

from langgraph.graph import END, StateGraph

from app.agent.nodes.calendar_agent import calendar_agent_node
from app.agent.nodes.compliance_agent import compliance_agent_node
from app.agent.nodes.jira_agent import jira_agent_node
from app.agent.nodes.planner_agent import planner_agent_node
from app.agent.nodes.reasoning_agent import parse_follow_up_response, reasoning_agent_node
from app.agent.nodes.response_generator import response_generation_node
from app.agent.nodes.submission_agent import submission_agent_node
from app.agent.nodes.teams_agent import teams_agent_node
from app.agent.state import AgentState

logger = logging.getLogger(__name__)

# Maximum number of follow-up loop iterations to prevent infinite loops
MAX_FOLLOW_UP_ITERATIONS = 3


# --- Wrapper Nodes ---


async def data_collection_node(state: AgentState) -> dict:
    """Run Jira, Calendar, and Teams agents concurrently using asyncio.gather.

    This wrapper provides parallel fan-out for data collection. All three
    agents run concurrently and their results are merged into a single
    state update. Individual agent failures are isolated — if one agent
    fails, the others still contribute their data.

    Args:
        state: The current AgentState with user_id and target_date set.

    Returns:
        Combined partial state update from all three data collection agents.
    """
    logger.info("Data Collection: starting parallel fetch for user=%s", state.get("user_id", ""))

    # Run all three agents concurrently
    results = await asyncio.gather(
        jira_agent_node(state),
        calendar_agent_node(state),
        teams_agent_node(state),
        return_exceptions=True,
    )

    # Merge results into a single state update
    merged: dict = {
        "jira_activities": [],
        "calendar_activities": [],
        "teams_activities": [],
        "agent_errors": list(state.get("agent_errors") or []),
    }

    agent_names = ["jira_agent", "calendar_agent", "teams_agent"]
    activity_keys = ["jira_activities", "calendar_activities", "teams_activities"]

    for i, result in enumerate(results):
        if isinstance(result, Exception):
            # Agent raised an unhandled exception
            logger.error(
                "Data Collection: %s raised exception: %s",
                agent_names[i],
                result,
            )
            merged["agent_errors"].append({
                "agent": agent_names[i],
                "error": str(result),
                "source": agent_names[i].replace("_agent", ""),
            })
        elif isinstance(result, dict):
            # Merge activity data
            if activity_keys[i] in result:
                merged[activity_keys[i]] = result[activity_keys[i]]
            # Merge any agent_errors from the individual agent
            if "agent_errors" in result:
                merged["agent_errors"] = result["agent_errors"]

    logger.info(
        "Data Collection: completed — jira=%d, calendar=%d, teams=%d, errors=%d",
        len(merged["jira_activities"]),
        len(merged["calendar_activities"]),
        len(merged["teams_activities"]),
        len(merged["agent_errors"]),
    )

    return merged


async def reasoning_node_wrapper(state: AgentState) -> dict:
    """Wrapper for reasoning_agent_node to match LangGraph's expected signature.

    The reasoning_agent_node accepts optional config_service and memory_service
    parameters. This wrapper calls it with defaults (None), allowing the node
    to instantiate its own services.

    Args:
        state: The current AgentState.

    Returns:
        Partial state update from reasoning_agent_node.
    """
    return await reasoning_agent_node(state)


async def compliance_node_wrapper(state: AgentState) -> dict:
    """Wrapper for compliance_agent_node to match LangGraph's expected signature.

    Args:
        state: The current AgentState.

    Returns:
        Partial state update from compliance_agent_node.
    """
    return await compliance_agent_node(state)


async def follow_up_node(state: AgentState) -> dict:
    """Parse user's follow-up response and increment follow_up_count.

    This node calls parse_follow_up_response to extract activities from the
    user's free-text message, then increments the follow_up_count to track
    loop iterations (bounded to MAX_FOLLOW_UP_ITERATIONS).

    Args:
        state: The current AgentState with the user's follow-up message.

    Returns:
        Partial state update with parsed activities and updated follow_up_count.
    """
    current_count = state.get("follow_up_count", 0)

    logger.info(
        "Follow-up Node: parsing response (iteration %d/%d) for user=%s",
        current_count + 1,
        MAX_FOLLOW_UP_ITERATIONS,
        state.get("user_id", ""),
    )

    result = await parse_follow_up_response(state)

    # Increment follow-up count
    result["follow_up_count"] = current_count + 1

    return result


# --- Routing Functions ---


def route_after_compliance(state: AgentState) -> str:
    """Route after the compliance agent determines completeness.

    If the timesheet is complete (gap <= 0): route to response_generator
    which will build the Adaptive Card for approval.

    If there's a gap (remaining_hours > 0): route to END. The compliance
    agent has already set a contextual response message asking the user
    what they worked on. The user's reply will be handled as a new
    invocation via the follow-up entry point.

    Args:
        state: The current AgentState with is_timesheet_complete set.

    Returns:
        Route key: "respond" or "end".
    """
    if state.get("is_timesheet_complete", False):
        return "respond"
    return "end"


def route_after_follow_up_compliance(state: AgentState) -> str:
    """Route after compliance check on follow-up activities.

    Same logic as route_after_compliance, but also checks the follow-up
    iteration count. If max iterations reached and still incomplete,
    route to response generator anyway to present what we have.

    Args:
        state: The current AgentState after follow-up compliance check.

    Returns:
        Route key: "respond" or "end".
    """
    is_complete = state.get("is_timesheet_complete", False)
    follow_up_count = state.get("follow_up_count", 0)

    if is_complete:
        return "respond"

    # If we've hit the max follow-up iterations, generate a response
    # with whatever we have rather than looping forever
    if follow_up_count >= MAX_FOLLOW_UP_ITERATIONS:
        logger.warning(
            "Follow-up loop reached max iterations (%d) for user=%s. "
            "Routing to response generator with current data.",
            MAX_FOLLOW_UP_ITERATIONS,
            state.get("user_id", ""),
        )
        return "respond"

    # Still has a gap and more iterations available — end and wait for user input
    return "end"


# --- Sub-Graph Construction ---


def build_autonomous_pipeline() -> StateGraph:
    """Build the autonomous pipeline sub-graph for the summarise_day flow.

    The pipeline follows this sequence:
    1. planner_agent: Parse target date and build collection plan
    2. data_collection: Parallel fan-out to Jira, Calendar, Teams agents
    3. reasoning_agent: Categorize, deduplicate, estimate hours
    4. compliance_agent: Calculate gap against daily target
    5. Conditional routing:
       - Complete → response_generator (builds Adaptive Card) → END
       - Gap exists → END (compliance response already set)

    Returns:
        A compiled StateGraph ready for invocation.
    """
    graph = StateGraph(AgentState)

    # Add nodes
    graph.add_node("planner", planner_agent_node)
    graph.add_node("data_collection", data_collection_node)
    graph.add_node("reasoning", reasoning_node_wrapper)
    graph.add_node("compliance", compliance_node_wrapper)
    graph.add_node("respond", response_generation_node)
    graph.add_node("submission", submission_agent_node)

    # Set entry point
    graph.set_entry_point("planner")

    # Linear edges: planner → data_collection → reasoning → compliance
    graph.add_edge("planner", "data_collection")
    graph.add_edge("data_collection", "reasoning")
    graph.add_edge("reasoning", "compliance")

    # Conditional edge after compliance
    graph.add_conditional_edges(
        "compliance",
        route_after_compliance,
        {
            "respond": "respond",
            "end": END,
        },
    )

    # Response generator leads to END
    graph.add_edge("respond", END)

    # Submission leads to END
    graph.add_edge("submission", END)

    return graph


def build_follow_up_pipeline() -> StateGraph:
    """Build the follow-up pipeline sub-graph for handling user responses to gap questions.

    This pipeline is invoked when the user responds to a follow-up question
    about unaccounted time. It parses their free-text, recalculates compliance,
    and determines if the timesheet is now complete.

    Flow:
    1. follow_up: Parse follow-up text into activities
    2. compliance: Recalculate gap with new activities
    3. Conditional routing:
       - Complete → response_generator → END
       - Still gap (iterations < MAX) → END (wait for more input)
       - Max iterations reached → response_generator → END

    Returns:
        A compiled StateGraph for follow-up handling.
    """
    graph = StateGraph(AgentState)

    # Add nodes
    graph.add_node("follow_up", follow_up_node)
    graph.add_node("compliance", compliance_node_wrapper)
    graph.add_node("respond", response_generation_node)

    # Set entry point
    graph.set_entry_point("follow_up")

    # Linear edges: follow_up → compliance
    graph.add_edge("follow_up", "compliance")

    # Conditional edge after compliance
    graph.add_conditional_edges(
        "compliance",
        route_after_follow_up_compliance,
        {
            "respond": "respond",
            "end": END,
        },
    )

    # Response generator leads to END
    graph.add_edge("respond", END)

    return graph


# --- Compiled Graphs ---

# Main autonomous pipeline: planner → data_collection → reasoning → compliance → ...
autonomous_pipeline = build_autonomous_pipeline().compile()

# Follow-up pipeline: parse_follow_up → compliance → ...
follow_up_pipeline = build_follow_up_pipeline().compile()
