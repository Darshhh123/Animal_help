import sqlite3
import uuid
from pathlib import Path
DB_PATH = Path(__file__).resolve().parents[1] / "animalcare.db"


class ManagedConnection(sqlite3.Connection):
    """SQLite connection that closes after ``with connect()`` exits."""

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


def connect():
    conn = sqlite3.connect(DB_PATH, timeout=30, factory=ManagedConnection)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=30000")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def init_db():
    with connect() as conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT, booking_id TEXT UNIQUE NOT NULL,
            pet_type TEXT NOT NULL, pet_name TEXT NOT NULL, service TEXT NOT NULL,
            appointment_date TEXT NOT NULL, appointment_time TEXT NOT NULL,
            owner_name TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'Booked',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)''')
        conn.execute('''CREATE TABLE IF NOT EXISTS knowledge_documents (
            filename TEXT PRIMARY KEY,
            document_id TEXT,
            document_hash TEXT,
            file_size INTEGER NOT NULL DEFAULT 0,
            category TEXT NOT NULL DEFAULT 'General',
            status TEXT NOT NULL DEFAULT 'uploaded',
            chunk_count INTEGER NOT NULL DEFAULT 0,
            uploaded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            last_indexed_at TEXT,
            error TEXT
        )''')
        columns = {row[1] for row in conn.execute('PRAGMA table_info(knowledge_documents)').fetchall()}
        if 'document_id' not in columns:
            conn.execute('ALTER TABLE knowledge_documents ADD COLUMN document_id TEXT')
        if 'category' not in columns:
            conn.execute("ALTER TABLE knowledge_documents ADD COLUMN category TEXT NOT NULL DEFAULT 'General'")
        rows = conn.execute('SELECT filename FROM knowledge_documents WHERE document_id IS NULL').fetchall()
        for row in rows:
            conn.execute('UPDATE knowledge_documents SET document_id=? WHERE filename=?', (str(uuid.uuid5(uuid.NAMESPACE_URL, 'animalcare:' + row[0])), row[0]))
        conn.execute('''CREATE TABLE IF NOT EXISTS activity_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT NOT NULL,
            message TEXT NOT NULL,
            filename TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )''')
        conn.execute('''CREATE TABLE IF NOT EXISTS doctors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            phone TEXT NOT NULL DEFAULT '',
            password_hash TEXT NOT NULL,
            specialty TEXT NOT NULL,
            clinic_name TEXT NOT NULL,
            open_time TEXT NOT NULL,
            close_time TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )''')
        conn.execute('''CREATE TABLE IF NOT EXISTS doctor_sessions (
            token TEXT PRIMARY KEY,
            doctor_id INTEGER NOT NULL,
            expires_at TEXT NOT NULL,
            FOREIGN KEY (doctor_id) REFERENCES doctors(id)
        )''')
        conn.execute('''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            phone TEXT NOT NULL DEFAULT '',
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )''')
        conn.execute('''CREATE TABLE IF NOT EXISTS user_sessions (
            token TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            expires_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )''')
        appointment_columns = {row[1] for row in conn.execute('PRAGMA table_info(appointments)').fetchall()}
        if 'user_id' not in appointment_columns:
            conn.execute('ALTER TABLE appointments ADD COLUMN user_id INTEGER REFERENCES users(id)')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_appointments_user_id ON appointments(user_id)')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_user_sessions_user_id ON user_sessions(user_id)')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_doctor_sessions_doctor_id ON doctor_sessions(doctor_id)')
    from .doctors import seed_default_doctor
    seed_default_doctor()


def record_activity(event_type: str, message: str, filename: str | None = None) -> None:
    with connect() as conn:
        conn.execute('INSERT INTO activity_events(event_type, message, filename) VALUES (?, ?, ?)', (event_type, message, filename))
