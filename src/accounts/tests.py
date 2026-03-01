from datetime import timedelta

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import StudentMagicLink, User
from classroom.models import Classroom, Enrollment, InviteLink


@override_settings(ALLOWED_TEACHER_DOMAINS=["liverpool.ac.uk"])
class TeacherDomainRestrictionTests(TestCase):
    def test_teacher_registration_rejects_non_allowed_domain(self):
        response = self.client.post(
            reverse("accounts:teacher_register"),
            data={
                "email": "teacher@gmail.com",
                "first_name": "Test",
                "last_name": "User",
                "password1": "safe-password-123",
                "password2": "safe-password-123",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(email="teacher@gmail.com").exists())


class MagicLinkLifecycleTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            email="teacher@liverpool.ac.uk",
            password="safe-password-123",
            role=User.Role.TEACHER,
        )
        self.classroom = Classroom.objects.create(
            owner=self.teacher,
            name="Biology 101",
            allowed_domains=["liverpool.ac.uk"],
        )
        self.student = User.objects.create_user(email="student@liverpool.ac.uk", role=User.Role.STUDENT)

    def test_magic_link_single_use(self):
        magic = StudentMagicLink.objects.create(user=self.student, classroom=self.classroom)
        verify_url = reverse("accounts:student_magic_verify", args=[magic.token])

        first = self.client.get(verify_url)
        self.assertEqual(first.status_code, 302)
        magic.refresh_from_db()
        self.assertIsNotNone(magic.used_at)
        self.assertTrue(Enrollment.objects.filter(student=self.student, classroom=self.classroom).exists())

        second = self.client.get(verify_url)
        self.assertEqual(second.status_code, 302)

    def test_magic_link_expiry(self):
        magic = StudentMagicLink.objects.create(
            user=self.student,
            classroom=self.classroom,
            expires_at=timezone.now() - timedelta(minutes=1),
        )
        response = self.client.get(reverse("accounts:student_magic_verify", args=[magic.token]))
        self.assertEqual(response.status_code, 302)
