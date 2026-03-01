import secrets
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.template.defaultfilters import slugify
from django.utils import timezone


def default_invite_expiry():
    return timezone.now() + timedelta(days=14)


class Classroom(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="owned_classrooms")
    name = models.CharField(max_length=180)
    slug = models.SlugField(max_length=220, unique=True)
    description = models.TextField(blank=True)
    allowed_domains = models.JSONField(default=list)
    repeat_enabled = models.BooleanField(default=True)
    repeat_window = models.PositiveIntegerField(default=100)
    exam_threshold_accuracy = models.DecimalField(max_digits=5, decimal_places=2, default=70.00)
    exam_threshold_coverage = models.DecimalField(max_digits=5, decimal_places=2, default=80.00)
    exam_question_count = models.PositiveIntegerField(default=20)
    exam_pass_threshold = models.DecimalField(max_digits=5, decimal_places=2, default=70.00)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name)
            candidate = base_slug
            i = 1
            while Classroom.objects.exclude(pk=self.pk).filter(slug=candidate).exists():
                i += 1
                candidate = f"{base_slug}-{i}"
            self.slug = candidate
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name

    @property
    def allowed_domains_normalized(self) -> list[str]:
        return [d.strip().lower() for d in self.allowed_domains if d and isinstance(d, str)]


class Enrollment(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        REMOVED = "removed", "Removed"

    classroom = models.ForeignKey(Classroom, on_delete=models.CASCADE, related_name="enrollments")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="enrollments")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("classroom", "student")

    def __str__(self) -> str:
        return f"{self.student.email} in {self.classroom.name}"


class InviteLink(models.Model):
    classroom = models.ForeignKey(Classroom, on_delete=models.CASCADE, related_name="invite_links")
    token = models.CharField(max_length=128, unique=True, default="", blank=True)
    expires_at = models.DateTimeField(default=default_invite_expiry)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.token:
            self.token = secrets.token_urlsafe(24)
        super().save(*args, **kwargs)

    @property
    def is_expired(self) -> bool:
        return timezone.now() > self.expires_at

    def __str__(self) -> str:
        return f"Invite for {self.classroom.name}"
