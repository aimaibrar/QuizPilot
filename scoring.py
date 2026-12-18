import json
from config import Config
from db import utc_now_iso


def get_grade_bands_for_quiz(db, quiz_id: int) -> list[tuple[str, float]]:
    """Return grade thresholds sorted from highest min_percent to lowest."""
    rows = db.execute(
        "SELECT grade, min_percent FROM grade_bands WHERE quiz_id = ? ORDER BY min_percent DESC",
        (quiz_id,),
    ).fetchall()
    if rows:
        return [(r["grade"], float(r["min_percent"])) for r in rows]
    return sorted(Config.DEFAULT_GRADE_BANDS, key=lambda b: b[1], reverse=True)


def resolve_grade(percentage: float, grade_bands: list[tuple[str, float]]) -> str:
    """Determine letter grade from percentage using configured grade bands."""
    ordered = sorted(grade_bands, key=lambda b: b[1], reverse=True)
    for grade, min_pct in ordered:
        if percentage >= min_pct:
            return grade
    return ordered[-1][0] if ordered else "F"


def score_and_finalize_attempt(
    db,
    attempt_id: int,
    selected_answers: dict[int, int] | dict[str, int],
    final_status: str = "submitted",
    now_iso: str | None = None,
) -> dict:
    """Persist student answers once, grade on the server, and store the result."""
    attempt = db.execute("SELECT * FROM attempts WHERE id = ?", (attempt_id,)).fetchone()
    if not attempt:
        raise ValueError(f"Attempt {attempt_id} not found.")

    # Idempotency: if already finalized, return stored result
    existing_result = db.execute(
        "SELECT * FROM results WHERE attempt_id = ?",
        (attempt_id,),
    ).fetchone()
    if attempt["status"] in ("submitted", "expired") and existing_result:
        return dict(existing_result)

    quiz_id = attempt["quiz_id"]
    student_id = attempt["student_id"]
    timestamp = now_iso or utc_now_iso()

    # Load authoritative quiz questions and points
    qq_rows = db.execute(
        """
        SELECT qq.question_id, qq.points
        FROM quiz_questions qq
        WHERE qq.quiz_id = ?
        """,
        (quiz_id,),
    ).fetchall()
    points_map = {r["question_id"]: float(r["points"]) for r in qq_rows}

    # Include only questions in this attempt's assigned question_order
    assigned_qids = json.loads(attempt["question_order"])
    if not points_map:
        points_map = {qid: 1.0 for qid in assigned_qids}

    # Load authoritative answer key from server DB (never exposed to client)
    placeholders = ",".join("?" for _ in assigned_qids)
    opt_rows = []
    if assigned_qids:
        opt_rows = db.execute(
            f"SELECT id, question_id, is_correct FROM options WHERE question_id IN ({placeholders})",
            tuple(assigned_qids),
        ).fetchall()

    valid_options_by_q: dict[int, set[int]] = {}
    correct_options_by_q: dict[int, set[int]] = {}
    for opt in opt_rows:
        qid = opt["question_id"]
        valid_options_by_q.setdefault(qid, set()).add(opt["id"])
        if opt["is_correct"]:
            correct_options_by_q.setdefault(qid, set()).add(opt["id"])

    # Normalize selected_answers keys/values to ints
    normalized_answers: dict[int, int] = {}
    for k, v in (selected_answers or {}).items():
        try:
            qid = int(k)
            oid = int(v) if v is not None and str(v).strip() != "" else None
        except (TypeError, ValueError):
            continue
        if qid in valid_options_by_q and oid in valid_options_by_q[qid]:
            normalized_answers[qid] = oid

    total_questions = len(assigned_qids)
    max_score = sum(points_map.get(qid, 1.0) for qid in assigned_qids)
    score = 0.0
    correct_count = 0

    for qid in assigned_qids:
        chosen_oid = normalized_answers.get(qid)
        db.execute(
            """
            INSERT INTO answers (attempt_id, question_id, option_id, answered_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(attempt_id, question_id) DO UPDATE SET
                option_id = excluded.option_id,
                answered_at = excluded.answered_at
            """,
            (attempt_id, qid, chosen_oid, timestamp),
        )
        if chosen_oid is not None and chosen_oid in correct_options_by_q.get(qid, set()):
            correct_count += 1
            score += points_map.get(qid, 1.0)

    percentage = round((score / max_score) * 100.0, 2) if max_score > 0 else 0.0
    grade_bands = get_grade_bands_for_quiz(db, quiz_id)
    grade = resolve_grade(percentage, grade_bands)

    db.execute(
        """
        UPDATE attempts
        SET submitted_at = ?, score = ?, max_score = ?, percentage = ?, grade = ?, status = ?
        WHERE id = ?
        """,
        (timestamp, score, max_score, percentage, grade, final_status, attempt_id),
    )

    db.execute(
        """
        INSERT INTO results (
            attempt_id, quiz_id, student_id, total_questions, correct_count,
            score, max_score, percentage, grade, graded_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(attempt_id) DO UPDATE SET
            total_questions = excluded.total_questions,
            correct_count = excluded.correct_count,
            score = excluded.score,
            max_score = excluded.max_score,
            percentage = excluded.percentage,
            grade = excluded.grade,
            graded_at = excluded.graded_at
        """,
        (
            attempt_id,
            quiz_id,
            student_id,
            total_questions,
            correct_count,
            score,
            max_score,
            percentage,
            grade,
            timestamp,
        ),
    )
    db.commit()

    return {
        "attempt_id": attempt_id,
        "quiz_id": quiz_id,
        "student_id": student_id,
        "total_questions": total_questions,
        "correct_count": correct_count,
        "score": score,
        "max_score": max_score,
        "percentage": percentage,
        "grade": grade,
        "graded_at": timestamp,
        "status": final_status,
    }
