from django.conf import settings
from django.db import models


class FocusEvent(models.Model):
    class EventType(models.TextChoices):
        BLUR = "blur", "Blur"
        HIDDEN = "hidden", "Hidden"
        RETURN = "return", "Return"

    class Context(models.TextChoices):
        PRACTICE = "practice", "Practice"
        EXAM = "exam", "Exam"

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="focus_events")
    classroom = models.ForeignKey("classroom.Classroom", on_delete=models.CASCADE, related_name="focus_events")
    event_type = models.CharField(max_length=16, choices=EventType.choices)
    context = models.CharField(max_length=16, choices=Context.choices, default=Context.PRACTICE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.student.email} {self.event_type} {self.created_at}"
