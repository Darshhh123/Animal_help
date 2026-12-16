"""Shared state passed between AnimalCare LangGraph nodes."""

from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    user_message: str
    session_id: str | None
    history: list[str]
    intent: str
    booking: dict[str, str]
    clear_booking: bool
    chunks: list[dict[str, Any]]
    sources: list[dict[str, Any]]
    answer: str
    used_rag: bool
    action_status: str
    activity: list[str]
