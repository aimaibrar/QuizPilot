import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from flask import current_app, g


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('admin', 'instructor', 'student')),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT NOT NULL,
    topic TEXT NOT NULL,
    difficulty TEXT NOT NULL CHECK (difficulty IN ('easy', 'medium', 'hard')),
    created_by INTEGER NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL,
    FOREIGN KEY (created_by) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS options (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id INTEGER NOT NULL,
    text TEXT NOT NULL,
    is_correct INTEGER NOT NULL DEFAULT 0 CHECK (is_correct IN (0, 1)),
    FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS quizzes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    instructions TEXT NOT NULL DEFAULT '',
    created_by INTEGER NOT NULL,
    question_count INTEGER NOT NULL CHECK (question_count >= 1),
    time_limit_min INTEGER NOT NULL CHECK (time_limit_min >= 1),
    per_question_sec INTEGER DEFAULT NULL,
    opens_at TEXT NOT NULL,
    closes_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'published', 'deactivated')),
    created_at TEXT NOT NULL,
    FOREIGN KEY (created_by) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS quiz_questions (
    quiz_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    points REAL NOT NULL DEFAULT 1.0 CHECK (points > 0),
    PRIMARY KEY (quiz_id, question_id),
    FOREIGN KEY (quiz_id) REFERENCES quizzes(id) ON DELETE CASCADE,
    FOREIGN KEY (question_id) REFERENCES questions(id)
);

CREATE TABLE IF NOT EXISTS grade_bands (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_id INTEGER,
    grade TEXT NOT NULL,
    min_percent REAL NOT NULL CHECK (min_percent >= 0 AND min_percent <= 100),
    FOREIGN KEY (quiz_id) REFERENCES quizzes(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    started_at TEXT NOT NULL,
    deadline_at TEXT NOT NULL,
    submitted_at TEXT DEFAULT NULL,
    question_order TEXT NOT NULL,
    option_orders TEXT NOT NULL,
    score REAL DEFAULT NULL,
    max_score REAL DEFAULT NULL,
    percentage REAL DEFAULT NULL,
    grade TEXT DEFAULT NULL,
    status TEXT NOT NULL DEFAULT 'in_progress' CHECK (status IN ('in_progress', 'submitted', 'expired')),
    UNIQUE (quiz_id, student_id),
    FOREIGN KEY (quiz_id) REFERENCES quizzes(id),
    FOREIGN KEY (student_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    option_id INTEGER DEFAULT NULL,
    answered_at TEXT NOT NULL,
    UNIQUE (attempt_id, question_id),
    FOREIGN KEY (attempt_id) REFERENCES attempts(id) ON DELETE CASCADE,
    FOREIGN KEY (question_id) REFERENCES questions(id),
    FOREIGN KEY (option_id) REFERENCES options(id)
);

CREATE TABLE IF NOT EXISTS results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_id INTEGER NOT NULL UNIQUE,
    quiz_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    total_questions INTEGER NOT NULL,
    correct_count INTEGER NOT NULL,
    score REAL NOT NULL,
    max_score REAL NOT NULL,
    percentage REAL NOT NULL,
    grade TEXT NOT NULL,
    graded_at TEXT NOT NULL,
    FOREIGN KEY (attempt_id) REFERENCES attempts(id) ON DELETE CASCADE,
    FOREIGN KEY (quiz_id) REFERENCES quizzes(id),
    FOREIGN KEY (student_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS focus_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_id INTEGER NOT NULL,
    event_type TEXT NOT NULL CHECK (event_type IN ('tab_hidden', 'focus_lost', 'returned')),
    occurred_at TEXT NOT NULL,
    FOREIGN KEY (attempt_id) REFERENCES attempts(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER DEFAULT NULL,
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id INTEGER DEFAULT NULL,
    details TEXT NOT NULL DEFAULT '',
    ip_address TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE INDEX IF NOT EXISTS idx_questions_topic_diff ON questions(topic, difficulty, is_active);
CREATE INDEX IF NOT EXISTS idx_options_question ON options(question_id);
CREATE INDEX IF NOT EXISTS idx_quizzes_status ON quizzes(status, opens_at, closes_at);
CREATE INDEX IF NOT EXISTS idx_attempts_student ON attempts(student_id, quiz_id);
CREATE INDEX IF NOT EXISTS idx_results_quiz_student ON results(quiz_id, student_id);
CREATE INDEX IF NOT EXISTS idx_focus_attempt ON focus_events(attempt_id);
CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_logs(created_at);
"""


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format (seconds precision)."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def open_connection(db_path: str) -> sqlite3.Connection:
    """Open a SQLite connection configured with WAL mode and foreign key checks."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn


def get_db() -> sqlite3.Connection:
    """Return the per-request SQLite connection stored on Flask's g object."""
    if "db" not in g:
        g.db = open_connection(current_app.config["DATABASE_PATH"])
    return g.db


def close_db(exception=None) -> None:
    """Close the per-request SQLite connection if present."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(db_path: str | None = None) -> None:
    """Initialize all database tables and indexes."""
    path = db_path or current_app.config["DATABASE_PATH"]
    conn = open_connection(path)
    try:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    finally:
        conn.close()


def run_backup(db_path: str, backup_dir: str, prefix: str = "qp_backup", daily: bool = False) -> Path:
    """Create a consistent SQLite online backup file and return its Path."""
    backup_root = Path(backup_dir)
    backup_root.mkdir(parents=True, exist_ok=True)
    if daily:
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        target = backup_root / f"{prefix}_daily_{stamp}.db"
    else:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        target = backup_root / f"{prefix}_{stamp}.db"

    src_conn = open_connection(db_path)
    dst_conn = sqlite3.connect(str(target))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()
    return target


def ensure_daily_backup(db_path: str, backup_dir: str) -> Path | None:
    """Create today's daily backup if it does not already exist."""
    if not Path(db_path).exists():
        return None
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    daily_path = Path(backup_dir) / f"qp_backup_daily_{stamp}.db"
    if daily_path.exists():
        return None
    return run_backup(db_path, backup_dir, daily=True)


def verify_backup_integrity(backup_path: str) -> tuple[bool, str]:
    """Run SQLite PRAGMA integrity_check on a backup database file."""
    conn = sqlite3.connect(backup_path)
    try:
        row = conn.execute("PRAGMA integrity_check;").fetchone()
        result = row[0] if row else "error"
        return (result == "ok", str(result))
    except sqlite3.Error as exc:
        return (False, str(exc))
    finally:
        conn.close()
