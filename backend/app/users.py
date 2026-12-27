"""Pet-owner accounts and expiring bearer sessions."""

import re
import secrets
from datetime import datetime, timedelta, timezone

from .database import connect

import bcrypt

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def hash_password(password: str, salt: str | None = None) -> str:
    del salt
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, stored: str) -> bool:
    if stored.startswith(("$2a$", "$2b$", "$2y$")):
        try:
            return bcrypt.checkpw(password.encode(), stored.encode())
        except ValueError:
            return False
    # Legacy PBKDF2 records remain readable; new credentials are bcrypt.
    try:
        import hashlib
        import hmac
        salt, digest = stored.split("$", 1)
    except ValueError:
        return False
    check = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000).hex()
    return hmac.compare_digest(check, digest)


def _public_user(row) -> dict:
    return {"id": row["id"], "full_name": row["full_name"], "email": row["email"], "phone": row["phone"] or ""}


def register(full_name: str, email: str, password: str, phone: str = "") -> tuple[dict, str]:
    full_name = full_name.strip()
    email = email.strip().lower()
    if len(full_name) < 2:
        raise ValueError("Full name must contain at least 2 characters.")
    if not _EMAIL_RE.match(email):
        raise ValueError("Enter a valid email address.")
    if len(password) < 8 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise ValueError("Password must be at least 8 characters and include a letter and a number.")
    with connect() as conn:
        if conn.execute("SELECT 1 FROM users WHERE lower(email)=?", (email,)).fetchone():
            raise ValueError("An account with that email already exists.")
        cursor = conn.execute(
            "INSERT INTO users(full_name, email, phone, password_hash) VALUES (?, ?, ?, ?)",
            (full_name, email, phone.strip(), hash_password(password)),
        )
        user_id = cursor.lastrowid
        row = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    return _public_user(row), _create_session(user_id)


def authenticate(email: str, password: str) -> tuple[dict, str] | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE lower(email)=lower(?)", (email.strip(),)).fetchone()
    if not row or not verify_password(password, row["password_hash"]):
        return None
    if not row["password_hash"].startswith(("$2a$", "$2b$", "$2y$")):
        with connect() as conn:
            conn.execute("UPDATE users SET password_hash=? WHERE id=?", (hash_password(password), row["id"]))
    return _public_user(row), _create_session(row["id"])


def _create_session(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    expires = (datetime.now(timezone.utc) + timedelta(hours=12)).isoformat()
    with connect() as conn:
        conn.execute("INSERT INTO user_sessions(token, user_id, expires_at) VALUES (?, ?, ?)", (token, user_id, expires))
    return token


def user_from_token(token: str) -> dict | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT u.* FROM user_sessions s JOIN users u ON u.id=s.user_id WHERE s.token=? AND s.expires_at>?",
            (token, datetime.now(timezone.utc).isoformat()),
        ).fetchone()
    return _public_user(row) if row else None


def delete_session(token: str) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM user_sessions WHERE token=?", (token,))
