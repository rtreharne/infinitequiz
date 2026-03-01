from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Case, FloatField, Value, When
from django.http import HttpResponseBadRequest, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render

from classroom.models import Classroom, Enrollment
from quiz.models import Attempt, ExamSession
from quiz.services import (
    calculate_student_metrics,
    create_exam_session,
    is_exam_unlocked,
    record_attempt,
    select_practice_question,
    submit_exam_answer,
)


def _student_enrolled(user, classroom):
    return Enrollment.objects.filter(classroom=classroom, student=user, status=Enrollment.Status.ACTIVE).exists()


@login_required
def student_dashboard(request):
    if request.user.is_teacher:
        return redirect("classroom:teacher_dashboard")

    enrollments = (
        Enrollment.objects.filter(student=request.user, status=Enrollment.Status.ACTIVE)
        .select_related("classroom")
        .order_by("-joined_at")
    )
    cards = []
    for enrollment in enrollments:
        classroom = enrollment.classroom
        metrics = calculate_student_metrics(request.user, classroom)
        cards.append(
            {
                "classroom": classroom,
                "metrics": metrics,
                "exam_unlocked": is_exam_unlocked(request.user, classroom),
            }
        )
    return render(request, "quiz/student_dashboard.html", {"cards": cards})


@login_required
def practice_page(request, slug: str):
    classroom = get_object_or_404(Classroom, slug=slug)
    if not request.user.is_student or not _student_enrolled(request.user, classroom):
        return HttpResponseForbidden("Not allowed")
    question = select_practice_question(request.user, classroom)
    metrics = calculate_student_metrics(request.user, classroom)
    return render(
        request,
        "quiz/practice.html",
        {"classroom": classroom, "question": question, "metrics": metrics},
    )


@login_required
def next_question_fragment(request, slug: str):
    classroom = get_object_or_404(Classroom, slug=slug)
    if not request.user.is_student or not _student_enrolled(request.user, classroom):
        return HttpResponseForbidden("Not allowed")
    question = select_practice_question(request.user, classroom)
    return render(request, "quiz/partials/_question_card.html", {"classroom": classroom, "question": question})


@login_required
def submit_practice_answer(request, slug: str):
    if request.method != "POST":
        return HttpResponseBadRequest("POST required")
    classroom = get_object_or_404(Classroom, slug=slug)
    if not request.user.is_student or not _student_enrolled(request.user, classroom):
        return HttpResponseForbidden("Not allowed")

    question_id = request.POST.get("question_id")
    selected_option = request.POST.get("selected_option")
    response_time_ms = request.POST.get("response_time_ms", "0")
    focus_loss_count = request.POST.get("focus_loss_count", "0")
    if not question_id or selected_option not in {"A", "B", "C", "D", "E"}:
        return HttpResponseBadRequest("Missing answer payload")

    question = get_object_or_404(classroom.questions, pk=question_id)
    attempt = record_attempt(
        request.user,
        classroom,
        question,
        selected_option,
        int(response_time_ms),
        int(focus_loss_count),
    )
    metrics = calculate_student_metrics(request.user, classroom)
    return render(
        request,
        "quiz/partials/_feedback_card.html",
        {"classroom": classroom, "attempt": attempt, "question": question, "metrics": metrics},
    )


@login_required
def metrics_fragment(request, slug: str):
    classroom = get_object_or_404(Classroom, slug=slug)
    if request.user.is_student and not _student_enrolled(request.user, classroom):
        return HttpResponseForbidden("Not allowed")

    if request.user.is_teacher and classroom.owner_id == request.user.id:
        attempts_qs = Attempt.objects.filter(classroom=classroom)
        attempts = attempts_qs.count()
        correct = attempts_qs.filter(is_correct=True).count()
        accuracy = round((correct / attempts) * 100.0, 2) if attempts else 0.0
        focus_avg = attempts_qs.aggregate(
            score=Avg(
                Case(
                    When(focus_loss_count=0, then=Value(1.0)),
                    default=Value(0.0),
                    output_field=FloatField(),
                )
            )
        )["score"]
        focus_score = round((focus_avg or 0.0) * 100.0, 2)
        metrics = {"attempts": attempts, "accuracy": accuracy, "coverage": 0.0, "focus_score": focus_score}
    else:
        metrics = calculate_student_metrics(request.user, classroom)
    return render(request, "quiz/partials/_metrics_strip.html", {"metrics": metrics})


@login_required
def exam_start(request, slug: str):
    classroom = get_object_or_404(Classroom, slug=slug)
    if not request.user.is_student or not _student_enrolled(request.user, classroom):
        return HttpResponseForbidden("Not allowed")
    if not is_exam_unlocked(request.user, classroom):
        messages.error(request, "Exam mode unlock requirements are not met yet.")
        return redirect("quiz:practice", slug=slug)

    session = create_exam_session(request.user, classroom)
    return redirect("quiz:exam_question", session_id=session.id, index=0)


@login_required
def exam_question(request, session_id: int, index: int):
    session = get_object_or_404(ExamSession.objects.select_related("classroom"), id=session_id, student=request.user)
    if session.status == ExamSession.Status.COMPLETED:
        return redirect("quiz:exam_result", session_id=session.id)

    item = session.session_questions.filter(order_index=index).select_related("question").first()
    if not item:
        return redirect("quiz:exam_result", session_id=session.id)
    metrics = calculate_student_metrics(request.user, session.classroom)
    return render(
        request,
        "quiz/exam_question.html",
        {"session": session, "item": item, "index": index, "total": session.session_questions.count(), "metrics": metrics},
    )


@login_required
def exam_submit(request, session_id: int, index: int):
    if request.method != "POST":
        return HttpResponseBadRequest("POST required")
    session = get_object_or_404(ExamSession, id=session_id, student=request.user)
    selected_option = request.POST.get("selected_option")
    if selected_option not in {"A", "B", "C", "D", "E"}:
        return HttpResponseBadRequest("Invalid option")
    submit_exam_answer(session, index, selected_option)
    session.refresh_from_db()
    if session.status == ExamSession.Status.COMPLETED:
        return redirect("quiz:exam_result", session_id=session.id)
    return redirect("quiz:exam_question", session_id=session.id, index=index + 1)


@login_required
def exam_result(request, session_id: int):
    session = get_object_or_404(ExamSession, id=session_id, student=request.user)
    rows = session.session_questions.select_related("question")
    passed = float(session.score_percent) >= float(session.pass_threshold)
    return render(request, "quiz/exam_result.html", {"session": session, "rows": rows, "passed": passed})
