import bcrypt
from flask_login import UserMixin
from db import get_db, utc_now_iso


class User(UserMixin):
    """Authenticated user model compatible with Flask-Login."""

    def __init__(self, row):
        self.id = row["id"]
        self.username = row["username"]
        self.full_name = row["full_name"]
        self.email = row["email"]
        self.password_hash = row["password_hash"]
        self.role = row["role"]
        self._is_active = bool(row["is_active"])
        self.created_at = row["created_at"]

    @property
    def is_active(self) -> bool:
        return self._is_active

    def check_password(self, plain_password: str) -> bool:
        if not plain_password:
            return False
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            self.password_hash.encode("utf-8"),
        )


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    salt = bcrypt.gensalt(rounds=10)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def get_user_by_id(user_id: int) -> User | None:
    db = get_db()
    row = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return User(row) if row else None


def get_user_by_username(username: str) -> User | None:
    db = get_db()
    row = db.execute(
        "SELECT * FROM users WHERE lower(username) = lower(?)",
        (username.strip(),),
    ).fetchone()
    return User(row) if row else None


def create_user(
    username: str,
    full_name: str,
    email: str,
    plain_password: str,
    role: str,
    is_active: bool = True,
) -> int:
    """Insert a new user record with a bcrypt password hash and return its ID."""
    db = get_db()
    pw_hash = hash_password(plain_password)
    cursor = db.execute(
        """
        INSERT INTO users (username, full_name, email, password_hash, role, is_active, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            username.strip(),
            full_name.strip(),
            email.strip().lower(),
            pw_hash,
            role,
            1 if is_active else 0,
            utc_now_iso(),
        ),
    )
    db.commit()
    return cursor.lastrowid
