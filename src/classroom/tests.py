from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from classroom.models import Classroom, InviteLink


class InviteLinkTests(TestCase):
    def test_invite_expiry_flag(self):
        teacher = User.objects.create_user(
            email="teacher@liverpool.ac.uk",
            password="safe-password-123",
            role=User.Role.TEACHER,
        )
        classroom = Classroom.objects.create(owner=teacher, name="Chemistry", allowed_domains=["liverpool.ac.uk"])
        invite = InviteLink.objects.create(classroom=classroom, expires_at=timezone.now() - timedelta(hours=1))
        self.assertTrue(invite.is_expired)
