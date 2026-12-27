"""Safe appointment tools backed by the existing SQLite appointments table."""

import re
import uuid
from datetime import date, datetime, timedelta
from typing import Any

from ..database import connect

BOOKING_ID_PATTERN = re.compile(r"^AC-[0-9A-F]{8}$", re.IGNORECASE)
VALID_PET_TYPES = {"dog", "cat"}


def _parse_date(value: str) -> date | None:
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def _parse_time(value: str) -> datetime | None:
    try:
        return datetime.strptime(value, "%H:%M")
    except ValueError:
        return None


def _clinic_hours() -> tuple[datetime | None, datetime | None]:
    from ..doctors import get_clinic_hours

    hours = get_clinic_hours()
    if not hours:
        return None, None
    return _parse_time(hours[0]), _parse_time(hours[1])


def _available_alternatives(appointment_date: str, appointment_time: str, opening: datetime, closing: datetime) -> list[str]:
    requested = _parse_time(appointment_time)
    if not requested:
        return []
    alternatives: list[str] = []
    cursor = opening
    with connect() as conn:
        booked = {
            row[0] for row in conn.execute(
                "SELECT appointment_time FROM appointments WHERE appointment_date=? AND status='Booked'",
                (appointment_date,),
            ).fetchall()
        }
    while cursor <= closing and len(alternatives) < 3:
        value = cursor.strftime("%H:%M")
        if value != appointment_time and value not in booked:
            alternatives.append(value)
        cursor += timedelta(minutes=30)
    return alternatives


def _required_text(value: str, field_name: str) -> str:
    value = (value or "").strip()
    if not value:
        raise ValueError(f"{field_name} is required.")
    return value


def check_availability(appointment_date: str, appointment_time: str) -> dict[str, Any]:
    """Check the actual demo calendar for an active booking at an exact slot.

    This database has no clinic-hours table, so an unused slot is reported as
    available only within the demo calendar and is labelled accordingly.
    """
    appointment_date = _required_text(appointment_date, "appointment_date")
    appointment_time = _required_text(appointment_time, "appointment_time")
    parsed_date = _parse_date(appointment_date)
    parsed_time = _parse_time(appointment_time)
    opening, closing = _clinic_hours()
    if not parsed_date or not parsed_time:
        return {"success": False, "available": False, "status": "invalid", "message": "Please provide a valid date (YYYY-MM-DD) and time (HH:MM)."}
    if parsed_date < date.today():
        return {"success": False, "available": False, "status": "invalid", "message": "The appointment date cannot be in the past."}
    if not opening or not closing:
        return {"success": False, "available": False, "status": "configuration_required", "message": "Clinic hours are not set yet. A doctor can set opening and closing times in the Doctor Portal."}
    if not opening <= parsed_time <= closing:
        return {"success": False, "available": False, "status": "outside_clinic_hours", "message": f"That time is outside clinic hours ({opening.strftime('%H:%M')}–{closing.strftime('%H:%M')})."}
    with connect() as conn:
        row = conn.execute(
            """SELECT 1 FROM appointments
               WHERE appointment_date=? AND appointment_time=? AND status='Booked'
               LIMIT 1""",
            (appointment_date, appointment_time),
        ).fetchone()
    available = row is None
    alternatives = [] if available else _available_alternatives(appointment_date, appointment_time, opening, closing)
    return {
        "success": True,
        "available": available,
        "status": "available" if available else "unavailable",
        "appointment_date": appointment_date,
        "appointment_time": appointment_time,
        "alternatives": alternatives,
        "demo": False,
        "message": (
            "The clinic slot is available."
            if available else "That clinic slot already has an active appointment. " + ("Available alternatives: " + ", ".join(alternatives) + "." if alternatives else "No alternative slots are currently available that day.")
        ),
    }


def book_appointment(
    pet_type: str,
    pet_name: str,
    owner_name: str,
    service: str,
    appointment_date: str,
    appointment_time: str,
    confirmed: bool = False,
    user_id: int | None = None,
) -> dict[str, Any]:
    """Book only a confirmed, validated, currently unused appointment slot."""
    values = {
        "pet_type": _required_text(pet_type, "pet_type").lower(),
        "pet_name": _required_text(pet_name, "pet_name"),
        "owner_name": _required_text(owner_name, "owner_name"),
        "service": _required_text(service, "service"),
        "appointment_date": _required_text(appointment_date, "appointment_date"),
        "appointment_time": _required_text(appointment_time, "appointment_time"),
    }
    if values["pet_type"] not in VALID_PET_TYPES:
        return {"success": False, "status": "invalid", "message": "Pet type must be dog or cat."}
    if not confirmed:
        return {"success": False, "status": "confirmation_required", "message": "Explicit confirmation is required before booking."}

    availability = check_availability(values["appointment_date"], values["appointment_time"])
    if not availability["available"]:
        return {"success": False, "status": "unavailable", "message": availability["message"]}

    booking_id = "AC-" + uuid.uuid4().hex[:8].upper()
    with connect() as conn:
        conn.execute(
            """INSERT INTO appointments
               (booking_id, pet_type, pet_name, service, appointment_date,
                appointment_time, owner_name, user_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                booking_id,
                values["pet_type"],
                values["pet_name"],
                values["service"],
                values["appointment_date"],
                values["appointment_time"],
                values["owner_name"],
                user_id,
            ),
        )
    return {
        "success": True,
        "status": "completed",
        "booking_id": booking_id,
        "demo": True,
        "message": "Appointment booked successfully in the demo calendar.",
    }


def get_appointments() -> dict[str, Any]:
    """Return safe aggregate demo-calendar information, not private history."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT status, COUNT(*) AS count FROM appointments GROUP BY status"
        ).fetchall()
    return {
        "success": True,
        "demo": True,
        "private_history_exposed": False,
        "message": "Private appointment history requires authentication and is not exposed.",
        "counts": {row["status"]: row["count"] for row in rows},
    }


def cancel_appointment(booking_id: str, confirmed: bool = False) -> dict[str, Any]:
    """Cancel one validated active booking after explicit user confirmation."""
    booking_id = _required_text(booking_id, "booking_id").upper()
    if not BOOKING_ID_PATTERN.fullmatch(booking_id):
        return {"success": False, "status": "invalid", "message": "Invalid booking ID format."}
    if not confirmed:
        return {"success": False, "status": "confirmation_required", "message": "Explicit confirmation is required before cancellation."}

    with connect() as conn:
        cursor = conn.execute(
            """UPDATE appointments SET status='Cancelled'
               WHERE booking_id=? AND status='Booked'""",
            (booking_id,),
        )
    if cursor.rowcount == 0:
        return {"success": False, "status": "not_found", "message": "Active booking not found."}
    return {
        "success": True,
        "status": "completed",
        "booking_id": booking_id,
        "demo": True,
        "message": "Appointment cancelled successfully in the demo calendar.",
    }
