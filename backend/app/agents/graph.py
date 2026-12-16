"""Compiled LangGraph workflow for AnimalCare AI chat."""

from copy import deepcopy
from typing import Literal

from langgraph.graph import END, START, StateGraph

from .nodes import appointment_node, general_node, rag_node, understand_intent
from .state import AgentState


def route_intent(state: AgentState) -> Literal["rag", "appointment", "general"]:
    if state.get("intent") == "PET_CARE_QUESTION":
        return "rag"
    if state.get("intent") in {"BOOK_APPOINTMENT", "CHECK_APPOINTMENT", "CANCEL_APPOINTMENT"}:
        return "appointment"
    return "general"


def build_graph():
    workflow = StateGraph(AgentState)
    workflow.add_node("understand_intent", understand_intent)
    workflow.add_node("rag", rag_node)
    workflow.add_node("appointment", appointment_node)
    workflow.add_node("general", general_node)
    workflow.add_edge(START, "understand_intent")
    workflow.add_conditional_edges(
        "understand_intent",
        route_intent,
        {"rag": "rag", "appointment": "appointment", "general": "general"},
    )
    workflow.add_edge("rag", END)
    workflow.add_edge("appointment", END)
    workflow.add_edge("general", END)
    return workflow.compile()


agent_graph = build_graph()
_session_bookings: dict[str, dict[str, str]] = {}
_session_history: dict[str, list[str]] = {}


def run_agent(message: str, session_id: str | None = None) -> AgentState:
    prior_booking = deepcopy(_session_bookings.get(session_id or ""))
    history = list(_session_history.get(session_id or "", []))[-6:]
    state = agent_graph.invoke({
        "user_message": message,
        "session_id": session_id,
        "history": history,
        "booking": prior_booking or {},
    })
    if session_id:
        turns = _session_history.setdefault(session_id, [])
        turns.append(message)
        del turns[:-6]
        if state.get("clear_booking"):
            _session_bookings.pop(session_id, None)
        elif state.get("booking"):
            _session_bookings[session_id] = deepcopy(state["booking"])
    return state
