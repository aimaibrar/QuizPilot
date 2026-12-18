import os
import secrets
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
BACKUP_DIR = BASE_DIR / "backups"


def _load_or_create_secret_key(instance_dir: Path) -> str:
    """Return SECRET_KEY from environment or persist a generated key outside VCS."""
    env_key = os.environ.get("QUIZPILOT_SECRET_KEY")
    if env_key:
        return env_key
    instance_dir.mkdir(parents=True, exist_ok=True)
    key_file = instance_dir / ".secret_key"
    if key_file.exists():
        stored = key_file.read_text(encoding="utf-8").strip()
        if stored:
            return stored
    generated = secrets.token_hex(32)
    key_file.write_text(generated, encoding="utf-8")
    return generated


class Config:
    """Base application configuration for QuizPilot."""

    SECRET_KEY = _load_or_create_secret_key(INSTANCE_DIR)
    DATABASE_PATH = str(INSTANCE_DIR / "qp.db")
    BACKUP_DIR = str(BACKUP_DIR)

    # Cookie & session security (Proposal Section 12.1)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("QUIZPILOT_HTTPS", "0") == "1"

    # CSRF protection enabled by default (can be toggled in isolated unit tests)
    CSRF_ENABLED = True

    # Default grade bands used when an instructor does not customize bands for a quiz
    DEFAULT_GRADE_BANDS = [
        ("A", 85.0),
        ("B", 70.0),
        ("C", 55.0),
        ("D", 40.0),
        ("F", 0.0),
    ]
