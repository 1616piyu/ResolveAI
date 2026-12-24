
from langgraph.graph import END, START, StateGraph

from app.agents.state import InvestigationState
from app.agents.nodes import (
    load_incident,
    retrieve_similar_incidents_node,
    retrieve_runbook_context_node,
    analyze_root_cause_node,
)


def route_after_load(state: InvestigationState) -> str:
    """Stop the workflow if incident loading failed."""
    if state.get("investigation_status") == "failed":
        return "stop"
    return "continue"


def build_investigation_graph():
    """Build and compile the incident investigation workflow."""
    workflow = StateGraph(InvestigationState)

    workflow.add_node("load_incident", load_incident)
    workflow.add_node(
        "retrieve_similar_incidents",
        retrieve_similar_incidents_node,
    )
    workflow.add_node(
        "retrieve_runbook_context",
        retrieve_runbook_context_node,
    )
    workflow.add_node(
        "analyze_root_cause",
        analyze_root_cause_node,
    )

    workflow.add_edge(START, "load_incident")

    workflow.add_conditional_edges(
        "load_incident",
        route_after_load,
        {
            "continue": "retrieve_similar_incidents",
            "stop": END,
        },
    )

    workflow.add_edge(
        "retrieve_similar_incidents",
        "retrieve_runbook_context",
    )

    workflow.add_edge(
        "retrieve_runbook_context",
        "analyze_root_cause",
    )

    workflow.add_edge("analyze_root_cause", END)

    return workflow.compile()


investigation_graph = build_investigation_graph()