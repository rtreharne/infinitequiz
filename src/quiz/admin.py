from django.contrib import admin

from quiz.models import Attempt, ExamSession, ExamSessionQuestion, Question


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("id", "classroom", "objective", "created_at")
    search_fields = ("stem", "explanation")


@admin.register(Attempt)
class AttemptAdmin(admin.ModelAdmin):
    list_display = ("student", "classroom", "question", "is_correct", "created_at")
    list_filter = ("is_correct",)


@admin.register(ExamSession)
class ExamSessionAdmin(admin.ModelAdmin):
    list_display = ("student", "classroom", "status", "score_percent", "started_at")
    list_filter = ("status",)


@admin.register(ExamSessionQuestion)
class ExamSessionQuestionAdmin(admin.ModelAdmin):
    list_display = ("exam_session", "order_index", "question", "is_correct")
