import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app import database, doctors, users


class AuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = database.DB_PATH
        database.DB_PATH = Path(self.temp_dir.name) / "auth.db"
        database.init_db()

    def tearDown(self):
        database.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def test_registration_hashes_password_and_rejects_duplicate_email(self):
        account, token = users.register("Test Owner", "OWNER@example.com", "StrongPass1", "555-0100")
        self.assertEqual(account["email"], "owner@example.com")
        self.assertTrue(token)
        conn = database.connect()
        try:
            stored = conn.execute("SELECT password_hash FROM users WHERE id=?", (account["id"],)).fetchone()[0]
        finally:
            conn.commit()
            conn.close()
        self.assertTrue(stored.startswith("$2b$"))
        self.assertNotIn("StrongPass1", stored)
        with self.assertRaisesRegex(ValueError, "already exists"):
            users.register("Another Owner", "owner@example.com", "StrongPass2", "")

    def test_user_login_rejects_bad_credentials_and_logout_invalidates_session(self):
        account, _ = users.register("Test Owner", "owner@example.com", "StrongPass1")
        self.assertIsNone(users.authenticate("owner@example.com", "wrong-password"))
        self.assertIsNone(users.authenticate("unknown@example.com", "StrongPass1"))
        logged_in, token = users.authenticate("owner@example.com", "StrongPass1")
        self.assertEqual(logged_in["id"], account["id"])
        self.assertEqual(users.user_from_token(token)["id"], account["id"])
        users.delete_session(token)
        self.assertIsNone(users.user_from_token(token))

    def test_expired_user_session_is_rejected(self):
        account, _ = users.register("Test Owner", "owner@example.com", "StrongPass1")
        conn = database.connect()
        try:
            conn.execute(
                "INSERT INTO user_sessions(token,user_id,expires_at) VALUES (?,?,?)",
                ("expired-token", account["id"], (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()),
            )
        finally:
            conn.commit()
            conn.close()
        self.assertIsNone(users.user_from_token("expired-token"))

    def test_doctor_and_owner_sessions_are_separate(self):
        _, user_token = users.register("Test Owner", "owner@example.com", "StrongPass1")
        conn = database.connect()
        try:
            conn.execute(
                "INSERT INTO doctors(full_name,email,phone,password_hash,specialty,clinic_name,open_time,close_time) VALUES (?,?,?,?,?,?,?,?)",
                ("Dr Test", "doctor@example.com", "", doctors.hash_password("DoctorPass1"), "Vet", "Clinic", "09:00", "17:00"),
            )
        finally:
            conn.commit()
            conn.close()
        doctor, doctor_token = doctors.authenticate("doctor@example.com", "DoctorPass1")
        self.assertEqual(doctor["email"], "doctor@example.com")
        self.assertIsNone(doctors.doctor_from_token(user_token))
        self.assertIsNone(users.user_from_token(doctor_token))
        doctors.delete_session(doctor_token)
        self.assertIsNone(doctors.doctor_from_token(doctor_token))


if __name__ == "__main__":
    unittest.main()
