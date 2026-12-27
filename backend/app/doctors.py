"""Doctor accounts, sessions, and clinic hours stored in SQLite."""

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

from .database import connect

import bcrypt

_ROUNDS = 200_000


def hash_password(password: str, salt: str | None = None) -> str:
    del salt
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, stored: str) -> bool:
    if stored.startswith(("$2a$", "$2b$", "$2y$")):
        try:
            return bcrypt.checkpw(password.encode(), stored.encode())
        except ValueError:
            return False
    # Existing PBKDF2 doctor records remain valid after the migration.
    try:
        salt, digest = stored.split("$", 1)
    except ValueError:
        return False
    check = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), _ROUNDS).hex()
    return hmac.compare_digest(check, digest)


def public_doctor(row) -> dict:
    return {
        "id": row["id"],
        "full_name": row["full_name"],
        "email": row["email"],
        "phone": row["phone"] or "",
        "specialty": row["specialty"],
        "clinic_name": row["clinic_name"],
        "open_time": row["open_time"],
        "close_time": row["close_time"],
    }


def seed_default_doctor() -> None:
    email = os.getenv("ANIMALCARE_DOCTOR_EMAIL", "").strip().lower()
    password = os.getenv("ANIMALCARE_DOCTOR_PASSWORD", "")
    if not email or not password:
        return
    with connect() as conn:
        existing = conn.execute("SELECT id FROM doctors LIMIT 1").fetchone()
        if existing:
            return
        conn.execute(
            """INSERT INTO doctors
               (full_name, email, phone, password_hash, specialty, clinic_name, open_time, close_time)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                "Dr. Anika Sharma",
                email,
                "555-0142",
                hash_password(password),
                "Veterinarian",
                "AnimalCare Clinic",
                "09:00",
                "17:00",
            ),
        )


def get_clinic_hours() -> tuple[str, str] | None:
    with connect() as conn:
        row = conn.execute("SELECT open_time, close_time FROM doctors ORDER BY id LIMIT 1").fetchone()
    if not row:
        return None
    return row["open_time"], row["close_time"]


def authenticate(email: str, password: str) -> tuple[dict, str] | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM doctors WHERE lower(email)=lower(?)", (email.strip(),)).fetchone()
    if not row or not verify_password(password, row["password_hash"]):
        return None
    if not row["password_hash"].startswith(("$2a$", "$2b$", "$2y$")):
        with connect() as conn:
            conn.execute("UPDATE doctors SET password_hash=? WHERE id=?", (hash_password(password), row["id"]))
    token = secrets.token_urlsafe(32)
    expires = (datetime.now(timezone.utc) + timedelta(hours=12)).isoformat()
    with connect() as conn:
        conn.execute(
            "INSERT INTO doctor_sessions(token, doctor_id, expires_at) VALUES (?, ?, ?)",
            (token, row["id"], expires),
        )
    return public_doctor(row), token


def doctor_from_token(token: str) -> dict | None:
    now = datetime.now(timezone.utc).isoformat()
    with connect() as conn:
        row = conn.execute(
            """SELECT d.* FROM doctor_sessions s
               JOIN doctors d ON d.id = s.doctor_id
               WHERE s.token=? AND s.expires_at > ?""",
            (token, now),
        ).fetchone()
    return public_doctor(row) if row else None


def delete_session(token: str) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM doctor_sessions WHERE token=?", (token,))


def _parse_clock(value: str) -> datetime:
    return datetime.strptime(value.strip(), "%H:%M")


def update_doctor(doctor_id: int, profile: dict, new_password: str | None = None) -> dict:
    try:
        opening = _parse_clock(profile["open_time"])
        closing = _parse_clock(profile["close_time"])
    except ValueError as error:
        raise ValueError("Use 24-hour times such as 09:00 and 17:00.") from error
    if opening >= closing:
        raise ValueError("Opening time must be earlier than closing time.")
    email = profile["email"].strip()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise ValueError("Enter a valid email address.")
    with connect() as conn:
        taken = conn.execute(
            "SELECT id FROM doctors WHERE lower(email)=lower(?) AND id!=?",
            (email, doctor_id),
        ).fetchone()
        if taken:
            raise ValueError("Another doctor already uses that email.")
        fields = (
            profile["full_name"].strip(),
            email,
            (profile.get("phone") or "").strip(),
            profile["specialty"].strip(),
            profile["clinic_name"].strip(),
            opening.strftime("%H:%M"),
            closing.strftime("%H:%M"),
            doctor_id,
        )
        conn.execute(
            """UPDATE doctors
               SET full_name=?, email=?, phone=?, specialty=?, clinic_name=?, open_time=?, close_time=?
               WHERE id=?""",
            fields,
        )
        if new_password:
            conn.execute(
                "UPDATE doctors SET password_hash=? WHERE id=?",
                (hash_password(new_password), doctor_id),
            )
        row = conn.execute("SELECT * FROM doctors WHERE id=?", (doctor_id,)).fetchone()
    return public_doctor(row)
