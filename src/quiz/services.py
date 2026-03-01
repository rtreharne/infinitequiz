import hashlib
import json
import random
import re
from decimal import Decimal

from django.conf import settings
from django.db.models import Avg, Case, Count, FloatField, Q, Value, When
from django.utils import timezone
from openai import OpenAI

from content.models import Chunk, LearningObjective
from quiz.models import Attempt, ExamSession, ExamSessionQuestion, Question


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def _question_hash(classroom_id: int, objective_id: int | None, stem: str) -> str:
    raw = f"{classroom_id}|{objective_id}|{_normalize(stem)}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _fallback_mcq(objective_text: str, context: str) -> dict:
    key = objective_text.split(" ")[0] if objective_text else "topic"
    return {
        "stem": f"Which statement best matches the key learning objective: {objective_text}?",
        "options": [
            f"It focuses on understanding {key}.",
            "It is unrelated to the uploaded material.",
            "It only tests memorization without context.",
            "It removes all need for evidence-based reasoning.",
            "It ignores the course themes entirely.",
        ],
        "correct_index": 0,
        "explanation": f"The uploaded content emphasizes {key} as part of the objective.",
    }


def _generate_mcq_from_openai(objective_text: str, context: str) -> dict:
    if not settings.OPENAI_API_KEY:
        return _fallback_mcq(objective_text, context)

    client = OpenAI(api_key=settings.OPENAI_API_KEY)
    prompt = (
        "Create one multiple-choice question with exactly 5 options. "
        "Exactly one option must be correct and 4 plausible distractors. "
        "Return JSON with keys: stem, options (array length 5), correct_index (0-4), explanation.\n\n"
        f"Learning objective: {objective_text}\n\nContext:\n{context[:8000]}"
    )
    try:
        response = client.chat.completions.create(
            model=settings.OPENAI_CHAT_MODEL,
            temperature=0.4,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": "You are a teaching assistant generating rigorous MCQs."},
                {"role": "user", "content": prompt},
            ],
        )
        payload = json.loads(response.choices[0].message.content or "{}")
        options = payload.get("options", [])
        if not isinstance(options, list) or len(options) != 5:
            raise ValueError("Invalid options")
        correct_index = int(payload.get("correct_index", 0))
        if correct_index < 0 or correct_index > 4:
            raise ValueError("Invalid correct index")
        return {
            "stem": str(payload.get("stem", "")).strip(),
            "options": [str(o).strip() for o in options],
            "correct_index": correct_index,
            "explanation": str(payload.get("explanation", "")).strip(),
        }
    except Exception:
        return _fallback_mcq(objective_text, context)


def calculate_student_metrics(student, classroom) -> dict:
    attempts = Attempt.objects.filter(student=student, classroom=classroom)
    attempt_count = attempts.count()
    correct_count = attempts.filter(is_correct=True).count()
    accuracy = (correct_count / attempt_count * 100.0) if attempt_count else 0.0

    objective_total = LearningObjective.objects.filter(classroom=classroom).count()
    covered = (
        attempts.filter(question__objective__isnull=False)
        .values("question__objective_id")
        .distinct()
        .count()
    )
    coverage = (covered / objective_total * 100.0) if objective_total else 0.0

    focus_avg = attempts.aggregate(
        score=Avg(
            Case(
                When(focus_loss_count=0, then=Value(1.0)),
                default=Value(0.0),
                output_field=FloatField(),
            )
        )
    )["score"]
    focus_score = (focus_avg or 0.0) * 100.0

    return {
        "attempts": attempt_count,
        "correct": correct_count,
        "accuracy": round(accuracy, 2),
        "coverage": round(coverage, 2),
        "focus_score": round(focus_score, 2),
    }


def is_exam_unlocked(student, classroom) -> bool:
    metrics = calculate_student_metrics(student, classroom)
    return (
        metrics["coverage"] >= float(classroom.exam_threshold_coverage)
        and metrics["accuracy"] >= float(classroom.exam_threshold_accuracy)
    )


def _target_objective(student, classroom):
    objectives = list(LearningObjective.objects.filter(classroom=classroom))
    if not objectives:
        return None
    objectives_by_id = {obj.id: obj for obj in objectives}
    attempted_ids = set(
        Attempt.objects.filter(student=student, classroom=classroom, question__objective__isnull=False)
        .values_list("question__objective_id", flat=True)
        .distinct()
    )
    uncovered = [obj for obj in objectives if obj.id not in attempted_ids]
    if uncovered:
        return random.choice(uncovered)

    scores = (
        Attempt.objects.filter(student=student, classroom=classroom, question__objective__isnull=False)
        .values("question__objective_id")
        .annotate(
            avg=Avg(
                Case(
                    When(is_correct=True, then=Value(1.0)),
                    default=Value(0.0),
                    output_field=FloatField(),
                )
            ),
            n=Count("id"),
        )
        .order_by("avg", "n")
    )
    weakest = scores.first()
    if weakest:
        weak_obj_id = weakest["question__objective_id"]
        return objectives_by_id.get(weak_obj_id, random.choice(objectives))
    return random.choice(objectives)


def _context_for_objective(classroom, objective, limit: int = 5):
    if objective and objective.keywords:
        query = Q()
        for keyword in objective.keywords[:4]:
            query |= Q(text__icontains=keyword)
        chunks = (
            Chunk.objects.filter(document__classroom=classroom)
            .filter(query)
            .order_by("-created_at")[:limit]
        )
        if chunks:
            return list(chunks)
    return list(Chunk.objects.filter(document__classroom=classroom).order_by("-created_at")[:limit])


def _create_question(classroom, objective, context_chunks: list[Chunk]) -> Question | None:
    if not context_chunks and not objective:
        return None
    objective_text = objective.objective if objective else "General comprehension"
    context_text = "\n\n".join(chunk.text for chunk in context_chunks)
    data = _generate_mcq_from_openai(objective_text, context_text)
    stem = data["stem"] or f"What is the best interpretation of {objective_text}?"
    q_hash = _question_hash(classroom.id, objective.id if objective else None, stem)

    existing = Question.objects.filter(classroom=classroom, generation_hash=q_hash).first()
    if existing:
        return existing

    options = data["options"]
    while len(options) < 5:
        options.append(f"Additional distractor {len(options)+1}")
    correct_option = ["A", "B", "C", "D", "E"][data["correct_index"]]
    return Question.objects.create(
        classroom=classroom,
        objective=objective,
        stem=stem,
        option_a=options[0],
        option_b=options[1],
        option_c=options[2],
        option_d=options[3],
        option_e=options[4],
        correct_option=correct_option,
        explanation=data["explanation"] or "The correct choice aligns with the objective.",
        generation_hash=q_hash,
        source_chunk_ids=[chunk.id for chunk in context_chunks],
    )


def select_practice_question(student, classroom) -> Question | None:
    attempts_qs = Attempt.objects.filter(student=student, classroom=classroom)
    attempts_count = attempts_qs.count()
    repeat_window = max(1, classroom.repeat_window)

    if classroom.repeat_enabled and attempts_count > 0 and attempts_count % repeat_window == 0:
        past_q_ids = list(
            attempts_qs.values_list("question_id", flat=True).distinct()[:100]
        )
        if past_q_ids:
            return Question.objects.filter(id__in=past_q_ids).order_by("?").first()

    recent_ids = list(attempts_qs.order_by("-created_at").values_list("question_id", flat=True)[:repeat_window])
    objective = _target_objective(student, classroom)

    candidate_qs = Question.objects.filter(classroom=classroom)
    if objective:
        obj_candidates = candidate_qs.filter(objective=objective).exclude(id__in=recent_ids)
        if obj_candidates.exists():
            return obj_candidates.order_by("?").first()
    generic = candidate_qs.exclude(id__in=recent_ids)
    if generic.exists():
        return generic.order_by("?").first()

    context_chunks = _context_for_objective(classroom, objective)
    created = _create_question(classroom, objective, context_chunks)
    if created:
        return created
    return candidate_qs.order_by("?").first()


def record_attempt(
    student,
    classroom,
    question: Question,
    selected_option: str,
    response_time_ms: int = 0,
    focus_loss_count: int = 0,
):
    is_correct = selected_option == question.correct_option
    return Attempt.objects.create(
        student=student,
        classroom=classroom,
        question=question,
        selected_option=selected_option,
        is_correct=is_correct,
        response_time_ms=max(0, int(response_time_ms)),
        focus_loss_count=max(0, int(focus_loss_count)),
    )


def create_exam_session(student, classroom) -> ExamSession:
    target_count = max(1, int(classroom.exam_question_count))
    session = ExamSession.objects.create(
        student=student,
        classroom=classroom,
        question_count=target_count,
        pass_threshold=classroom.exam_pass_threshold,
    )

    questions = list(Question.objects.filter(classroom=classroom).order_by("?")[:target_count])
    question_ids = {q.id for q in questions}

    # Bound generation to keep exam start responsive and avoid web worker timeouts.
    max_generation_attempts = 6
    attempts = 0
    while len(questions) < target_count and attempts < max_generation_attempts:
        attempts += 1
        objective = _target_objective(student, classroom)
        generated = _create_question(classroom, objective, _context_for_objective(classroom, objective))
        if not generated:
            break
        if generated.id in question_ids:
            continue
        questions.append(generated)
        question_ids.add(generated.id)

    if len(questions) != target_count:
        session.question_count = len(questions)
        session.save(update_fields=["question_count"])

    ExamSessionQuestion.objects.bulk_create(
        [
            ExamSessionQuestion(exam_session=session, question=question, order_index=idx)
            for idx, question in enumerate(questions)
        ]
    )
    return session


def submit_exam_answer(session: ExamSession, order_index: int, selected_option: str):
    item = session.session_questions.get(order_index=order_index)
    item.selected_option = selected_option
    item.is_correct = selected_option == item.question.correct_option
    item.answered_at = timezone.now()
    item.save(update_fields=["selected_option", "is_correct", "answered_at"])

    answered = session.session_questions.exclude(is_correct=None).count()
    total = session.session_questions.count()
    if total and answered >= total:
        correct = session.session_questions.filter(is_correct=True).count()
        percent = round((correct / total) * 100.0, 2)
        session.status = ExamSession.Status.COMPLETED
        session.score_percent = Decimal(str(percent))
        session.finished_at = timezone.now()
        session.save(update_fields=["status", "score_percent", "finished_at"])
