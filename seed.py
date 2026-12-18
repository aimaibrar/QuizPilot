from datetime import timedelta
from audit import log_audit
from config import Config
from db import get_db, utc_now_iso
from models import create_user
from timing import to_utc_iso, utc_now


SAMPLE_MCQS = [
    {
        "topic": "Software Architecture",
        "difficulty": "easy",
        "text": "In a three-tier web architecture, which layer is responsible for storing persistent application data?",
        "options": [
            ("Presentation Layer", False),
            ("Application Layer", False),
            ("Data Layer", True),
            ("Browser DOM Layer", False),
        ],
    },
    {
        "topic": "Software Architecture",
        "difficulty": "medium",
        "text": "Why does QuizPilot keep the MCQ answer key strictly on the Flask server instead of sending it to the browser?",
        "options": [
            ("To reduce HTML page font sizes", False),
            ("To prevent students from inspecting DevTools to see correct answers", True),
            ("Because SQLite cannot export boolean columns", False),
            ("To allow students to change their grades manually", False),
        ],
    },
    {
        "topic": "Databases",
        "difficulty": "easy",
        "text": "Which SQLite journal mode allows concurrent readers while a write transaction is in progress?",
        "options": [
            ("DELETE mode", False),
            ("WAL (Write-Ahead Logging) mode", True),
            ("MEMORY mode", False),
            ("OFF mode", False),
        ],
    },
    {
        "topic": "Databases",
        "difficulty": "medium",
        "text": "Which SQL practice prevents SQL injection vulnerabilities in Flask + SQLite applications?",
        "options": [
            ("Concatenating user inputs with f-strings", False),
            ("Using parameterised queries with ? placeholders", True),
            ("Disabling foreign key constraints", False),
            ("Storing queries inside HTML hidden inputs", False),
        ],
    },
    {
        "topic": "Databases",
        "difficulty": "hard",
        "text": "How does QuizPilot enforce the 'one attempt per student per quiz' rule at the database level?",
        "options": [
            ("A browser cookie flag", False),
            ("A UNIQUE (quiz_id, student_id) constraint on the attempts table", True),
            ("A JavaScript localStorage counter", False),
            ("A foreign key on the audit_logs table", False),
        ],
    },
    {
        "topic": "Security",
        "difficulty": "easy",
        "text": "Which password hashing algorithm is designed to be adaptive and resistant to brute-force attacks?",
        "options": [
            ("MD5", False),
            ("SHA-1", False),
            ("bcrypt", True),
            ("Base64 encoding", False),
        ],
    },
    {
        "topic": "Security",
        "difficulty": "medium",
        "text": "What HTTP status code should a Flask server return when an authenticated student tries to access an Admin-only route?",
        "options": [
            ("200 OK", False),
            ("302 Found", False),
            ("403 Forbidden", True),
            ("404 Not Found", False),
        ],
    },
    {
        "topic": "Security",
        "difficulty": "medium",
        "text": "Which cookie attribute helps mitigate Cross-Site Scripting (XSS) theft of session cookies?",
        "options": [
            ("HttpOnly", True),
            ("Max-Age=0", False),
            ("Content-Type: text/plain", False),
            ("Accept-Encoding", False),
        ],
    },
    {
        "topic": "Security",
        "difficulty": "hard",
        "text": "Why must quiz submission deadlines be validated on the server rather than relying solely on a JavaScript countdown timer?",
        "options": [
            ("JavaScript timers cannot display minutes and seconds", False),
            ("Client clocks and JavaScript code can be paused or manipulated by the user", True),
            ("Browsers automatically delete POST requests after 60 seconds", False),
            ("Flask cannot render JavaScript files", False),
        ],
    },
    {
        "topic": "Software Process",
        "difficulty": "easy",
        "text": "In Scrum, what is a time-boxed iteration (typically 2 weeks) that produces a working product increment?",
        "options": [
            ("Waterfall Phase", False),
            ("Sprint", True),
            ("Gantt Milestone", False),
            ("Risk Register", False),
        ],
    },
    {
        "topic": "Software Process",
        "difficulty": "medium",
        "text": "Which XP practice encourages writing automated tests for critical rules (such as grading and timer logic) before or alongside implementation?",
        "options": [
            ("Big Bang Integration", False),
            ("Test-First Development", True),
            ("Manual Register Entry", False),
            ("Code Obfuscation", False),
        ],
    },
    {
        "topic": "Web Development",
        "difficulty": "easy",
        "text": "Which template engine does Flask use by default to render server-side HTML pages?",
        "options": [
            ("React", False),
            ("Jinja2", True),
            ("Angular", False),
            ("JSP", False),
        ],
    },
    {
        "topic": "Web Development",
        "difficulty": "medium",
        "text": "Which JavaScript library is used in QuizPilot to render class score distributions and per-question analytics?",
        "options": [
            ("Chart.js", True),
            ("NumPy", False),
            ("bcrypt", False),
            ("Waitress", False),
        ],
    },
    {
        "topic": "Web Development",
        "difficulty": "hard",
        "text": "Which browser event fires when a student switches away from the quiz tab or minimizes the browser window?",
        "options": [
            ("DOMContentLoaded", False),
            ("visibilitychange (document.hidden)", True),
            ("onload", False),
            ("resize", False),
        ],
    },
    {
        "topic": "Testing & Quality",
        "difficulty": "medium",
        "text": "In QuizPilot's project objectives, what does Objective O5 verify?",
        "options": [
            ("Urdu language translation", False),
            ("100 concurrent students with 95% of responses under 2 seconds", True),
            ("Webcam proctoring accuracy", False),
            ("Exporting Excel pivot tables", False),
        ],
    },
]


def seed_if_empty() -> bool:
    """Populate initial demo accounts, question bank, and sample quiz if DB is empty."""
    db = get_db()
    existing_users = db.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"]
    if existing_users > 0:
        return False

    admin_id = create_user(
        username="admin",
        full_name="Aima Ibrar (Admin)",
        email="admin@quizpilot.edu",
        plain_password="Admin@123",
        role="admin",
    )
    instructor_id = create_user(
        username="instructor",
        full_name="Fatima Khalid (Instructor)",
        email="instructor@quizpilot.edu",
        plain_password="Instructor@123",
        role="instructor",
    )
    student1_id = create_user(
        username="student1",
        full_name="Amna Javaid (2025-CYS-19)",
        email="student1@quizpilot.edu",
        plain_password="Student@123",
        role="student",
    )
    create_user(
        username="student2",
        full_name="Ansa Ismail (2025-CYS-20)",
        email="student2@quizpilot.edu",
        plain_password="Student@123",
        role="student",
    )

    now_iso = utc_now_iso()
    question_ids = []
    for item in SAMPLE_MCQS:
        cur = db.execute(
            """
            INSERT INTO questions (text, topic, difficulty, created_by, is_active, created_at)
            VALUES (?, ?, ?, ?, 1, ?)
            """,
            (item["text"], item["topic"], item["difficulty"], instructor_id, now_iso),
        )
        qid = cur.lastrowid
        question_ids.append(qid)
        for opt_text, is_corr in item["options"]:
            db.execute(
                "INSERT INTO options (question_id, text, is_correct) VALUES (?, ?, ?)",
                (qid, opt_text, 1 if is_corr else 0),
            )

    # Create a published sample quiz open for 30 days
    now_dt = utc_now()
    opens_iso = to_utc_iso(now_dt - timedelta(hours=1))
    closes_iso = to_utc_iso(now_dt + timedelta(days=30))
    demo_qids = question_ids[:8]

    quiz_cur = db.execute(
        """
        INSERT INTO quizzes (
            title, description, instructions, created_by, question_count,
            time_limit_min, per_question_sec, opens_at, closes_at, status, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'published', ?)
        """,
        (
            "CMPE-311 Software Engineering — Quiz 1",
            "Covers Three-Tier Architecture, SQLite WAL Mode, Security, and Scrum/XP Fundamentals.",
            "Answer all questions before the timer expires. Only one attempt is allowed. Tab-switching events are logged for instructor review.",
            instructor_id,
            len(demo_qids),
            10,
            None,
            opens_iso,
            closes_iso,
            now_iso,
        ),
    )
    quiz_id = quiz_cur.lastrowid

    for qid in demo_qids:
        db.execute(
            "INSERT INTO quiz_questions (quiz_id, question_id, points) VALUES (?, ?, 1.0)",
            (quiz_id, qid),
        )

    for grade, min_pct in Config.DEFAULT_GRADE_BANDS:
        db.execute(
            "INSERT INTO grade_bands (quiz_id, grade, min_percent) VALUES (?, ?, ?)",
            (quiz_id, grade, min_pct),
        )

    db.commit()

    log_audit(admin_id, "SYSTEM_SEEDED", "system", None, "Initialized sample accounts, 15 MCQs, and 1 published demo quiz", ip_address="system")
    return True


if __name__ == "__main__":
    from app import create_app

    app = create_app()
    with app.app_context():
        created = seed_if_empty()
        print("Seeded sample data." if created else "Database already contains users; skipping seed.")
