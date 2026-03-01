from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from accounts.forms import StudentMagicRequestForm, TeacherLoginForm, TeacherSignUpForm
from accounts.models import StudentMagicLink, User
from classroom.models import Enrollment, InviteLink


def _email_domain(email: str) -> str:
    return email.strip().split("@")[-1].lower()


def _teacher_domain_allowed(email: str) -> bool:
    allowed = settings.ALLOWED_TEACHER_DOMAINS
    if not allowed:
        return True
    return _email_domain(email) in allowed


def teacher_register(request):
    if request.user.is_authenticated:
        return redirect("core:home")
    form = TeacherSignUpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"]
        if not _teacher_domain_allowed(email):
            form.add_error("email", "This email domain is not allowed for teacher registration.")
        else:
            user = form.save()
            login(request, user)
            messages.success(request, "Account created.")
            return redirect("core:home")
    return render(request, "accounts/teacher_register.html", {"form": form})


def teacher_login(request):
    if request.user.is_authenticated:
        return redirect("core:home")
    form = TeacherLoginForm(request.POST or None, request=request)
    if request.method == "POST" and form.is_valid():
        login(request, form.cleaned_data["user"])
        return redirect("core:home")
    return render(request, "accounts/teacher_login.html", {"form": form})


@login_required
def logout_view(request):
    logout(request)
    return redirect("accounts:teacher_login")


def request_student_magic_link(request, token: str):
    invite = get_object_or_404(InviteLink, token=token, is_active=True)
    if invite.is_expired:
        messages.error(request, "Invite link has expired.")
        return redirect("accounts:teacher_login")

    form = StudentMagicRequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].lower()
        email_domain = _email_domain(email)
        if email_domain not in invite.classroom.allowed_domains_normalized:
            form.add_error("email", "Email domain is not allowed for this class.")
        else:
            user, _ = User.objects.get_or_create(email=email, defaults={"role": User.Role.STUDENT})
            if user.role != User.Role.STUDENT:
                form.add_error("email", "This email belongs to a teacher account.")
                return render(
                    request,
                    "accounts/student_magic_request.html",
                    {"form": form, "invite": invite},
                )

            magic = StudentMagicLink.objects.create(user=user, classroom=invite.classroom)
            verify_url = request.build_absolute_uri(reverse("accounts:student_magic_verify", args=[magic.token]))

            send_mail(
                subject=f"Your quiz access link for {invite.classroom.name}",
                message=f"Use this secure login link (expires in 20 minutes): {verify_url}",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )
            messages.success(request, "Magic link sent. Check your email.")
            return redirect("accounts:student_magic_request", token=token)

    return render(request, "accounts/student_magic_request.html", {"form": form, "invite": invite})


def verify_student_magic_link(request, token: str):
    magic = get_object_or_404(StudentMagicLink, token=token)
    if not magic.is_valid():
        messages.error(request, "Magic link is invalid or expired.")
        return redirect("accounts:teacher_login")

    magic.used_at = timezone.now()
    magic.save(update_fields=["used_at"])
    Enrollment.objects.get_or_create(
        classroom=magic.classroom,
        student=magic.user,
        defaults={"status": Enrollment.Status.ACTIVE},
    )
    login(request, magic.user)
    messages.success(request, "You are now logged in.")
    return redirect("quiz:student_dashboard")
