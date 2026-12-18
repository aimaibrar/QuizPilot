import random
import secrets


def build_student_order(
    question_ids: list[int],
    options_by_question: dict[int, list[int]],
    seed: str | None = None,
) -> tuple[list[int], dict[str, list[int]]]:
    """Return a per-student shuffled question order and shuffled option orders.

    Uses a dedicated PRNG instance seeded with `seed` (or a cryptographically
    random seed) so two students receive independent orderings.
    """
    rng = random.Random(seed if seed is not None else secrets.token_hex(16))

    shuffled_questions = list(question_ids)
    rng.shuffle(shuffled_questions)

    shuffled_options: dict[str, list[int]] = {}
    for qid in shuffled_questions:
        opts = list(options_by_question.get(qid, []))
        rng.shuffle(opts)
        shuffled_options[str(qid)] = opts

    return shuffled_questions, shuffled_options
