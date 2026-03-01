from django.urls import path

from quiz import views

app_name = "quiz"

urlpatterns = [
    path("dashboard/", views.student_dashboard, name="student_dashboard"),
    path("<slug:slug>/practice/", views.practice_page, name="practice"),
    path("<slug:slug>/practice/next/", views.next_question_fragment, name="practice_next"),
    path("<slug:slug>/practice/submit/", views.submit_practice_answer, name="practice_submit"),
    path("<slug:slug>/metrics/", views.metrics_fragment, name="metrics"),
    path("<slug:slug>/exam/start/", views.exam_start, name="exam_start"),
    path("exam/<int:session_id>/q/<int:index>/", views.exam_question, name="exam_question"),
    path("exam/<int:session_id>/q/<int:index>/submit/", views.exam_submit, name="exam_submit"),
    path("exam/<int:session_id>/result/", views.exam_result, name="exam_result"),
]
