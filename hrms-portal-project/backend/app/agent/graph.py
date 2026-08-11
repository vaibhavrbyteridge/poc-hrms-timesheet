"""LangGraph graph definition for the AI timesheet assistant agent.

Implements the following node sequence:
- intent_classification → (unknown → response_generation, else → context_retrieval)
- context_retrieval → reasoning
- reasoning → (write operation → confirmation, else → response_generation)
- confirmation → (confirmed → persistence, rejected → response_generation)
- persistence → response_generation
- response_generation → END

Write operations (create_entry, update_entry) must go through confirmation
before persistence (Requirement 14.4). Read operations (query_entries,
summarise_day, general_question) skip confirmation and persistence.
"""

from langgraph.graph import END, StateGraph

from app.agent.autonomous_pipeline import autonomous_pipeline
from app.agent.nodes.context_retriever import retrieve_context_node
from app.agent.nodes.intent_classifier import classify_intent_node
from app.agent.nodes.reasoner import reasoning_node
from app.agent.nodes.response_generator import response_generation_node
from app.agent.nodes.confirmation import confirmation_node
from app.agent.nodes.persistence import persistence_node
from app.agent.state import AgentState

# --- Write operation intents that require confirmation before persistence ---
WRITE_INTENTS = {"create_entry", "update_entry"}


# --- Autonomous Pipeline Node Wrapper ---


async def autonomous_pipeline_node(state: AgentState) -> dict:
    """Invoke the autonomous pipeline sub-graph as a node in the main graph.

    This wrapper allows the compiled autonomous pipeline sub-graph to be
    registered as a regular node in the main agent graph. It delegates
    the summarise_day flow to the multi-agent pipeline.

    After pipeline execution, it converts analyzed_activities into draft_entries
    so the existing confirmation/persistence flow can handle approval.

    Args:
        state: The current agent state with intent="summarise_day".

    Returns:
        Partial state update from the autonomous pipeline execution.
    """
    from datetime import date

    result = await autonomous_pipeline.ainvoke(state)

    # Convert analyzed activities to draft_entries for the confirmation flow
    # This enables the existing approve/reject mechanism to persist entries
    analyzed = result.get("analyzed_activities", [])
    if analyzed:
        today_str = result.get("target_date") or date.today().isoformat()
        draft_entries = []
        for activity in analyzed:
            hours = activity.get("hours", 0.0)
            if hours > 0:  # Only include activities with positive hours
                draft_entries.append({
                    "entry_date": today_str,
                    "project_name": activity.get("jira_ref") or activity.get("category", "General"),
                    "description": activity.get("description", ""),
                    "jira_ref": activity.get("jira_ref"),
                    "hours": hours,
                    "source": "ai_agent",
                })
        result["draft_entries"] = draft_entries
        # Mark confirmation required so the persistence node can handle approval
        result["confirmation_required"] = True

    return result


# --- Routing Functions ---


def route_after_classification(state: AgentState) -> str:
    """Route after intent classification.

    If intent is 'unknown', skip directly to response generation.
    If intent is 'summarise_day', route to the autonomous pipeline.
    Otherwise, proceed to context retrieval.
    """
    if state.get("intent") == "unknown":
        return "respond"
    if state.get("intent") == "summarise_day":
        return "autonomous_pipeline"
    return "retrieve_context"


def route_after_reasoning(state: AgentState) -> str:
    """Route after reasoning.

    If a write operation requiring confirmation, route to confirmation node.
    Otherwise, route directly to response generation.
    """
    if state.get("confirmation_required"):
        return "confirm"
    return "respond"


def route_after_confirmation(state: AgentState) -> str:
    """Route after confirmation.

    If user confirmed, proceed to persistence.
    If user rejected (or not confirmed), route to response generation.
    """
    if state.get("user_confirmed"):
        return "persist"
    return "respond"


# --- Graph Construction ---


def build_agent_graph() -> StateGraph:
    """Build and return the compiled LangGraph agent graph.

    The graph enforces the following flow per Requirement 14.4:
    - Write operations: intent_classification → context_retrieval → reasoning
      → confirmation → persistence → response_generation
    - Read operations: intent_classification → context_retrieval → reasoning
      → response_generation
    - Unknown intents: intent_classification → response_generation
    """
    graph = StateGraph(AgentState)

    # Add nodes
    graph.add_node("classify_intent", classify_intent_node)
    graph.add_node("retrieve_context", retrieve_context_node)
    graph.add_node("reason", reasoning_node)
    graph.add_node("confirm", confirmation_node)
    graph.add_node("persist", persistence_node)
    graph.add_node("respond", response_generation_node)
    graph.add_node("autonomous_pipeline", autonomous_pipeline_node)

    # Set entry point
    graph.set_entry_point("classify_intent")

    # Add edges
    graph.add_conditional_edges(
        "classify_intent",
        route_after_classification,
        {
            "retrieve_context": "retrieve_context",
            "respond": "respond",
            "autonomous_pipeline": "autonomous_pipeline",
        },
    )
    graph.add_edge("retrieve_context", "reason")
    graph.add_edge("autonomous_pipeline", "respond")
    graph.add_conditional_edges(
        "reason",
        route_after_reasoning,
        {
            "confirm": "confirm",
            "respond": "respond",
        },
    )
    graph.add_conditional_edges(
        "confirm",
        route_after_confirmation,
        {
            "persist": "persist",
            "respond": "respond",
        },
    )
    graph.add_edge("persist", "respond")
    graph.add_edge("respond", END)

    return graph


# Compiled graph instance ready for invocation
agent_graph = build_agent_graph().compile()
