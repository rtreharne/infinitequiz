from django.conf import settings
from django.db import models


class Question(models.Model):
    class Option(models.TextChoices):
        A = "A", "A"
        B = "B", "B"
        C = "C", "C"
        D = "D", "D"
        E = "E", "E"

    classroom = models.ForeignKey("classroom.Classroom", on_delete=models.CASCADE, related_name="questions")
    objective = models.ForeignKey("content.LearningObjective", on_delete=models.SET_NULL, null=True, blank=True, related_name="questions")
    stem = models.TextField()
    option_a = models.CharField(max_length=400)
    option_b = models.CharField(max_length=400)
    option_c = models.CharField(max_length=400)
    option_d = models.CharField(max_length=400)
    option_e = models.CharField(max_length=400)
    correct_option = models.CharField(max_length=1, choices=Option.choices)
    explanation = models.TextField()
    difficulty = models.PositiveSmallIntegerField(default=2)
    generation_hash = models.CharField(max_length=64)
    source_chunk_ids = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("classroom", "generation_hash")
        ordering = ["-created_at"]

    def __str__(self):
        return self.stem[:80]

    def options(self) -> dict[str, str]:
        return {
            "A": self.option_a,
            "B": self.option_b,
            "C": self.option_c,
            "D": self.option_d,
            "E": self.option_e,
        }


class Attempt(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="attempts")
    classroom = models.ForeignKey("classroom.Classroom", on_delete=models.CASCADE, related_name="attempts")
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="attempts")
    selected_option = models.CharField(max_length=1, choices=Question.Option.choices)
    is_correct = models.BooleanField(default=False)
    response_time_ms = models.PositiveIntegerField(default=0)
    focus_loss_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class ExamSession(models.Model):
    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", "In Progress"
        COMPLETED = "completed", "Completed"

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="exam_sessions")
    classroom = models.ForeignKey("classroom.Classroom", on_delete=models.CASCADE, related_name="exam_sessions")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.IN_PROGRESS)
    question_count = models.PositiveIntegerField(default=20)
    pass_threshold = models.DecimalField(max_digits=5, decimal_places=2, default=70.00)
    score_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0.00)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return f"Exam {self.id} ({self.student.email})"


class ExamSessionQuestion(models.Model):
    exam_session = models.ForeignKey(ExamSession, on_delete=models.CASCADE, related_name="session_questions")
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    order_index = models.PositiveIntegerField()
    selected_option = models.CharField(max_length=1, choices=Question.Option.choices, blank=True)
    is_correct = models.BooleanField(null=True, blank=True)
    answered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["order_index"]
        unique_together = ("exam_session", "order_index")
