"""LangGraph nodes for intent routing, RAG, Gemini, and safe appointment actions."""

import logging
import os
import re
from datetime import date, datetime
from typing import Any

from google import genai

from ..tools.appointment_tools import (
    book_appointment,
    cancel_appointment,
    check_availability,
    get_appointments,
)
from ..tools.rag_tool import search_pet_care_knowledge
from .state import AgentState

logger = logging.getLogger(__name__)

GENERAL_FALLBACK = (
    "Add GEMINI_API_KEY to backend/.env to enable AI answers. "
    "For urgent symptoms, contact a veterinarian."
)
INTENTS = {
    "BOOK_APPOINTMENT",
    "CHECK_APPOINTMENT",
    "CANCEL_APPOINTMENT",
    "PET_CARE_QUESTION",
    "GENERAL_CHAT",
}
KNOWLEDGE_WORDS = {
    "pet", "dog", "cat", "puppy", "kitten", "feeding", "food", "diet", "symptom",
    "health", "care", "vaccine", "vaccination", "dehydration", "grooming", "nutrition",
    "vomit", "wound", "flea", "tick", "exercise", "toxic", "poison",
}
SERVICE_WORDS = (
    "routine checkup", "health checkup", "dental checkup", "checkup",
    "vaccination", "vaccine", "grooming", "dental", "consultation",
)


def _has_confirmation(message: str) -> bool:
    return bool(re.search(r"\b(yes|confirm(?:ed)?|go ahead|proceed|do it)\b", message.lower()))


def _extract(pattern: str, message: str) -> str | None:
    match = re.search(pattern, message, re.IGNORECASE)
    return match.group(1).strip(" ,.") if match else None


def _parse_date(value: str | None) -> str | None:
    if not value:
        return None
    normalized = re.sub(r"(\d{1,2})(st|nd|rd|th)", r"\1", value.strip(), flags=re.IGNORECASE)
    for pattern in ("%Y-%m-%d", "%d %B %Y", "%d %b %Y", "%B %d %Y", "%b %d %Y"):
        try:
            return datetime.strptime(normalized, pattern).date().isoformat()
        except ValueError:
            continue
    return None


def _parse_time(value: str | None) -> str | None:
    if not value:
        return None
    text = re.sub(r"\s+", " ", value.strip().lower())
    text = re.sub(r"^at\s+", "", text)
    match = re.fullmatch(r"(morning|afternoon|evening)\s+(\d{1,2})(?::(\d{2}))?", text)
    if match:
        period, hour_text, minute_text = match.groups()
        hour = int(hour_text)
        minute = int(minute_text or "00")
        if hour > 12 or minute > 59:
            return None
        if period == "morning" and hour == 12:
            hour = 0
        elif period in {"afternoon", "evening"} and hour < 12:
            hour += 12
        return f"{hour:02d}:{minute:02d}"
    match = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", text)
    if not match:
        return None
    hour_text, minute_text, period = match.groups()
    hour = int(hour_text)
    minute = int(minute_text or "00")
    if minute > 59 or hour > 23 or (period and hour > 12):
        return None
    if period == "pm" and hour < 12:
        hour += 12
    if period == "am" and hour == 12:
        hour = 0
    return f"{hour:02d}:{minute:02d}"


def _extract_date(message: str) -> str | None:
    match = re.search(r"\b\d{4}-\d{1,2}-\d{1,2}\b|\b\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]+\s+\d{4}\b|\b[A-Za-z]+\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4}\b", message, re.IGNORECASE)
    return _parse_date(match.group(0) if match else None)


def _extract_time(message: str) -> str | None:
    match = re.search(r"\b(?:morning|afternoon|evening)\s+\d{1,2}(?::\d{2})?\b|\b(?:[01]?\d|2[0-3])(?::[0-5]\d)\s*(?:am|pm)?\b|\b(?:[01]?\d|2[0-3])\s*(?:am|pm)\b|\bat\s+(?:[01]?\d|2[0-3])\b", message, re.IGNORECASE)
    return _parse_time(match.group(0) if match else None)


def _extract_service(message: str) -> str | None:
    lower = message.lower()
    for service in sorted(SERVICE_WORDS, key=len, reverse=True):
        if service in lower:
            return service.title()
    match = re.search(r"\b(?:service\s*(?:is|:)?|for)\s+([A-Za-z][A-Za-z -]{1,39}?)(?=\s+(?:on|at|owner|my name)|[,.;]|$)", message, re.IGNORECASE)
    return match.group(1).strip() if match else None


def _booking_fields(message: str) -> dict[str, str | None]:
    pet_type = _extract(r"\b(dog|cat)\b", message)
    pet_name = _extract(r"\b(?:dog|cat)\s*(?:,|named|called)\s*([A-Za-z][A-Za-z0-9 -]{0,39}?)(?=\s*,|\s+my name is|\s+owner|\s+for|\s+(?:routine|vaccination|grooming|dental|checkup)|\s+on|\s+at|$)", message)
    if not pet_name:
        pet_name = _extract(r"(?:pet\s+name|named|called)\s*(?:is|:)?\s*([A-Za-z][A-Za-z0-9 -]{0,39}?)(?=\s+(?:for|owner|service|on|at)|[,.;]|$)", message)
    owner_name = _extract(r"my\s+name\s+is\s+([A-Za-z][A-Za-z .'-]{1,59}?)(?=\s*,|\s+(?:and\s+)?(?:routine|vaccination|grooming|dental|checkup)|\s+for\b|\s+on\b|\s+at\b|$)", message)
    if not owner_name:
        owner_name = _extract(r"owner(?:'s)?(?:\s+name)?\s*(?:is|:)?\s*([A-Za-z][A-Za-z .'-]{1,59}?)(?=\s+(?:for|service|on|at)\b|[,.;]|$)", message)
    return {
        "pet_type": pet_type.lower() if pet_type else None,
        "pet_name": pet_name,
        "owner_name": owner_name,
        "service": _extract_service(message),
        "appointment_date": _extract_date(message),
        "appointment_time": _extract_time(message),
    }
    return {
        "pet_type": _extract(r"\b(dog|cat)\b", message),
        "pet_name": _extract(
            r"(?:pet\s+name|named|called)\s*(?:is|:)?\s*([A-Za-z][A-Za-z0-9 -]{0,39}?)(?=\s+(?:for|owner|service|on|at)\b|[,.;]|$)",
            message,
        ),
        "owner_name": _extract(
            r"owner(?:'s)?(?:\s+name)?\s*(?:is|:)?\s*([A-Za-z][A-Za-z0-9 -]{0,39}?)(?=\s+(?:for|service|on|at)\b|[,.;]|$)",
            message,
        ),
        "service": _extract(
            r"(?:service\s*(?:is|:)?|for)\s*([A-Za-z][A-Za-z0-9 -]{0,39}?)(?=\s+(?:owner|on|at)\b|[,.;]|$)",
            message,
        ),
        "appointment_date": _extract(r"\b(\d{4}-\d{2}-\d{2})\b", message),
        "appointment_time": _extract(r"\b((?:[01]?\d|2[0-3]):[0-5]\d)\b", message),
    }


def _sources(chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result = []
    seen = set()
    for chunk in chunks:
        source = (chunk.get("source_filename"), chunk.get("page_number"))
        if not source[0] or source[1] is None or source in seen:
            continue
        seen.add(source)
        result.append({"filename": source[0], "page_number": source[1]})
    return result


def _call_gemini(prompt: str) -> str:
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        return GENERAL_FALLBACK
    client = genai.Client(api_key=key)
    result = client.models.generate_content(
        model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"), contents=prompt
    )
    return result.text or "Please try asking in another way."


def understand_intent(state: AgentState) -> AgentState:
    """Classify requests deterministically before any tool can be executed."""
    message = state["user_message"]
    lower = message.lower()
    fields = _booking_fields(message)
    pending = state.get("booking") or {}
    if "cancel" in lower or "cancellation" in lower:
        intent = "CANCEL_APPOINTMENT"
    elif any(term in lower for term in ("availability", "available", "open slot", "free slot")):
        intent = "CHECK_APPOINTMENT"
    elif pending or any(term in lower for term in ("book", "booking", "appointment", "schedule", "clinic", "vet")) or (fields["pet_type"] and fields["appointment_date"] and fields["appointment_time"]):
        intent = "BOOK_APPOINTMENT"
    elif any(word in re.findall(r"[a-z]+", lower) for word in KNOWLEDGE_WORDS) or "pet care" in lower:
        intent = "PET_CARE_QUESTION"
    else:
        intent = "GENERAL_CHAT"
    return {**state, "intent": intent, "action_status": "none"}


def rag_node(state: AgentState) -> AgentState:
    chunks: list[dict[str, Any]] = []
    try:
        chunks = search_pet_care_knowledge(state["user_message"])
    except Exception:
        logger.exception("RAG tool failed")

    context = "\n\n".join(
        f"Source filename: {chunk['source_filename']} | Page number: {chunk['page_number']}\n{chunk['content']}"
        for chunk in chunks
    ) or "(The knowledge base returned no relevant context.)"
    prompt = (
        "You are AnimalCare AI. Answer the pet-care question using only the retrieved context. "
        "Never invent veterinary facts, citations, filenames, or page numbers. If the context "
        "is insufficient, say that the AnimalCare knowledge base does not contain sufficient "
        "information. Include the supporting source filename and page number. Do not diagnose "
        "emergencies, prescribe medicines or doses, or replace a veterinarian.\n\n"
        f"Retrieved context:\n{context}\n\nUser question: {state['user_message']}"
    )
    answer = _call_gemini(prompt)
    sources = _sources(chunks)
    if sources and not all(
        f"{source['filename']} (page {source['page_number']})" in answer
        for source in sources
    ):
        answer += "\n\nSources: " + ", ".join(
            f"{source['filename']} (page {source['page_number']})" for source in sources
        )
    return {
        **state,
        "answer": answer,
        "chunks": chunks,
        "sources": sources,
        "used_rag": bool(chunks),
        "action_status": "none",
        "activity": ["Understanding pet-care question", "Searching knowledge base", "Generating answer"],
    }


def general_node(state: AgentState) -> AgentState:
    prompt = (
        "You are AnimalCare AI for cats and dogs. Answer conversationally and safely. "
        "Do not diagnose emergencies, prescribe medicines or doses, or replace a veterinarian. "
        f"User: {state['user_message']}"
    )
    return {
        **state,
        "answer": _call_gemini(prompt),
        "sources": [],
        "used_rag": False,
        "action_status": "none",
        "activity": ["Understanding your question", "Generating answer"],
    }


def appointment_node(state: AgentState) -> AgentState:
    message = state["user_message"]
    lower = message.lower()

    if state.get("intent") == "CANCEL_APPOINTMENT":
        booking_id = _extract(r"\b(AC-[0-9A-F]{8})\b", message)
        if not booking_id:
            return {**state, "answer": "Please provide the booking ID, such as AC-12AB34CD.", "action_status": "missing_information", "sources": [], "used_rag": False, "activity": ["Understanding appointment request", "Waiting for booking ID"]}
        if not _has_confirmation(message):
            return {**state, "answer": f"Please explicitly confirm cancellation of booking {booking_id}.", "action_status": "confirmation_required", "sources": [], "used_rag": False, "activity": ["Understanding appointment request", "Validating cancellation", "Waiting for user confirmation"]}
        result = cancel_appointment(booking_id, confirmed=True)
        return {**state, "answer": result["message"], "action_status": result["status"], "sources": [], "used_rag": False, "activity": ["Understanding appointment request", "Validating cancellation", "Appointment cancellation processed"]}

    if state.get("intent") == "CHECK_APPOINTMENT":
        fields = _booking_fields(message)
        if not fields["appointment_date"] or not fields["appointment_time"]:
            return {**state, "answer": "Please provide the appointment date and time to check availability.", "action_status": "missing_information", "sources": [], "used_rag": False, "activity": ["Understanding appointment request", "Extracting appointment details", "Waiting for date and time"]}
        result = check_availability(fields["appointment_date"], fields["appointment_time"])
        status = "available" if result["available"] else result.get("status", "unavailable")
        return {**state, "answer": result["message"], "action_status": status, "sources": [], "used_rag": False, "activity": ["Understanding appointment request", "Extracting appointment details", "Checking clinic availability"]}

    if any(term in lower for term in ("my appointments", "list appointments", "appointment history")):
        result = get_appointments()
        return {**state, "answer": result["message"], "action_status": "not_authenticated", "sources": [], "used_rag": False}

    fields = {**(state.get("booking") or {}), **{key: value for key, value in _booking_fields(message).items() if value}}
    if re.search(r"\b(no|no thanks|not now|do not|don't)\b", lower) and state.get("booking"):
        return {**state, "booking": {}, "clear_booking": True, "answer": "Okay, I did not book the appointment.", "action_status": "declined", "sources": [], "used_rag": False, "activity": ["Understanding appointment request", "Booking cancelled by user"]}

    missing = [name.replace("_", " ") for name in ("pet_type", "pet_name", "owner_name", "service", "appointment_date", "appointment_time") if not fields.get(name)]
    if missing:
        return {**state, "booking": fields, "answer": "To book an appointment, please provide: " + ", ".join(missing) + ".", "action_status": "missing_information", "sources": [], "used_rag": False, "activity": ["Understanding appointment request", "Extracting appointment details", "Waiting for missing appointment details"]}

    availability = check_availability(fields["appointment_date"], fields["appointment_time"])
    if not availability["available"]:
        return {**state, "booking": fields, "answer": availability["message"], "action_status": availability.get("status", "unavailable"), "sources": [], "used_rag": False, "activity": ["Understanding appointment request", "Extracting appointment details", "Validating appointment information", "Checking clinic availability"]}
    summary = (
        f"Pet: {fields['pet_name']}\nPet type: {fields['pet_type'].title()}\nOwner: {fields['owner_name']}\n"
        f"Service: {fields['service']}\nDate: {fields['appointment_date']}\nTime: {fields['appointment_time']}\n\n"
        "Would you like me to confirm and book this appointment?"
    )
    if not _has_confirmation(message):
        return {**state, "booking": fields, "answer": summary, "action_status": "confirmation_required", "sources": [], "used_rag": False, "activity": ["Understanding appointment request", "Extracting appointment details", "Validating appointment information", "Checking clinic availability", "Waiting for user confirmation"]}

    result = book_appointment(**fields, confirmed=True)  # type: ignore[arg-type]
    if result.get("success"):
        answer = f"{result['message']}\nBooking ID: {result['booking_id']}\nPet: {fields['pet_name']}\nOwner: {fields['owner_name']}\nService: {fields['service']}\nDate: {fields['appointment_date']}\nTime: {fields['appointment_time']}\nStatus: {result['status']}"
        return {**state, "booking": {}, "clear_booking": True, "answer": answer, "action_status": result["status"], "sources": [], "used_rag": False, "activity": ["Understanding appointment request", "Extracting appointment details", "Validating appointment information", "Checking clinic availability", "Saving appointment", "Appointment successfully booked"]}
    return {**state, "booking": fields, "answer": result["message"], "action_status": result["status"], "sources": [], "used_rag": False, "activity": ["Understanding appointment request", "Saving appointment failed"]}
