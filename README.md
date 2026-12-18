# QuizPilot — Smart Quiz System

**QuizPilot** is a complete, locally hostable web-based Smart Quiz System developed for **CMPE-311 Software Engineering (Department of Computer Engineering, UET Lahore)**. It provides role-based dashboards for Administrators, Instructors, and Students with server-enforced timers, per-student randomisation, instant auto-grading, analytics, audit logging, and daily SQLite WAL backups.

---

## Technology Stack

- **Language:** Python 3.10+ (tested on Python 3.14)
- **Backend Framework:** Flask (`Flask-Login` for sessions, `bcrypt` for adaptive password hashing)
- **Frontend:** HTML5, CSS3, JavaScript, Bootstrap 5, Chart.js
- **Template Engine:** Jinja2 (server-side rendering)
- **Database:** SQLite (WAL mode, foreign keys enforced, online backups)
- **Testing & Production Server:** `pytest`, `waitress`

---

## Quick Start & Installation

### 1. Create & Activate Virtual Environment (Recommended)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install Dependencies

```powershell
pip install -r requirements.txt
```

### 3. Initialize & Seed Sample Data (Optional — auto-runs on first start)

```powershell
python seed.py
```

### 4. Run the Application

**Development mode:**
```powershell
python app.py
```

**Production LAN mode (Waitress WSGI server, recommended for multi-user class sessions):**
```powershell
waitress-serve --host=0.0.0.0 --port=5000 --threads=16 --call "app:create_app"
```

Open your browser to **http://127.0.0.1:5000**

---

## Default Sample Accounts

| Role | Username | Password | Capabilities |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin` | `Admin@123` | User CRUD, roles, password resets, audit logs, database backups |
| **Instructor** | `instructor` | `Instructor@123` | Question bank, quiz builder, grade bands, publish/deactivate, reports, CSV export |
| **Student 1** | `student1` | `Student@123` | Available quizzes, timed quiz taking, instant scores & history |
| **Student 2** | `student2` | `Student@123` | Available quizzes, independent shuffled question/option order |

---

## Running Automated Tests & 100-User Load Test

```powershell
# Run functional, security, timing, and grading tests
python -m pytest -v

# Run 100-concurrent-student load benchmark (Objective O5)
python -m tests.load_test
```

---

## Project Structure

```
QuizPilot/
├── app.py                     # Flask app factory, LoginManager, CSRF, daily backup hook
├── config.py                  # Config, SECRET_KEY persistence, cookie flags, grade bands
├── db.py                      # 11-table SQLite schema, WAL mode, online backup & integrity check
├── models.py                  # Flask-Login UserMixin & bcrypt helpers
├── security.py                # @role_required RBAC decorator & CSRF token verification
├── shuffle.py                 # Per-student question & option randomisation
├── timing.py                  # Server-side quiz windows & deadline enforcement
├── scoring.py                 # Server-side auto-grading & configurable grade bands
├── audit.py                   # Append-only audit log helper
├── seed.py                    # Initial demo accounts, 15 MCQs, and 1 published quiz
├── blueprints/                # auth, dashboard, users, audit_logs, questions, quizzes, attempts, results
├── templates/                 # Jinja2 templates for all 3 roles + errors
├── static/                    # Purple/dark-blue/white CSS, countdown timer JS, Chart.js helpers
├── docs/                      # Architecture, ERD, Project Documentation, Test Report
└── tests/                     # Pytest suite & 100-user Waitress load test
```
