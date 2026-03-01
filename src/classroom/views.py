from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from classroom.forms import ClassroomForm
from classroom.models import Classroom, Enrollment, InviteLink
from content.forms import DocumentUploadForm
from content.models import Document
from content.tasks import process_document


def _ensure_teacher(user):
    return user.is_authenticated and user.is_teacher


@login_required
def teacher_dashboard(request):
    if not _ensure_teacher(request.user):
        return redirect("quiz:student_dashboard")
    classrooms = (
        Classroom.objects.filter(owner=request.user)
        .annotate(student_count=Count("enrollments", distinct=True), doc_count=Count("documents", distinct=True))
        .order_by("-created_at")
    )
    return render(request, "classroom/teacher_dashboard.html", {"classrooms": classrooms})


@login_required
def classroom_create(request):
    if not _ensure_teacher(request.user):
        return redirect("quiz:student_dashboard")
    form = ClassroomForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        classroom = form.save(commit=False)
        classroom.owner = request.user
        classroom.save()
        InviteLink.objects.create(classroom=classroom)
        messages.success(request, "Classroom created.")
        return redirect("classroom:detail", slug=classroom.slug)
    return render(request, "classroom/classroom_form.html", {"form": form, "title": "Create Classroom"})


@login_required
def classroom_edit(request, slug: str):
    classroom = get_object_or_404(Classroom, slug=slug, owner=request.user)
    form = ClassroomForm(request.POST or None, instance=classroom)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Classroom settings updated.")
        return redirect("classroom:detail", slug=classroom.slug)
    return render(request, "classroom/classroom_form.html", {"form": form, "title": "Edit Classroom"})


@login_required
def classroom_detail(request, slug: str):
    classroom = get_object_or_404(Classroom, slug=slug, owner=request.user)
    invite = classroom.invite_links.filter(is_active=True).order_by("-created_at").first()
    invite_url = request.build_absolute_uri(reverse("accounts:student_magic_request", args=[invite.token])) if invite else None
    upload_form = DocumentUploadForm(request.POST or None, request.FILES or None)

    if request.method == "POST" and upload_form.is_valid():
        document: Document = upload_form.save(commit=False)
        document.classroom = classroom
        document.uploaded_by = request.user
        document.file_type = document.detect_type()
        document.save()
        process_document.delay(document.id)
        messages.success(request, "Document uploaded and queued for processing.")
        return redirect("classroom:detail", slug=classroom.slug)

    docs = classroom.documents.order_by("-uploaded_at")
    enrollments = classroom.enrollments.select_related("student").order_by("-joined_at")[:20]
    return render(
        request,
        "classroom/classroom_detail.html",
        {
            "classroom": classroom,
            "invite_url": invite_url,
            "upload_form": upload_form,
            "documents": docs,
            "enrollments": enrollments,
        },
    )


@login_required
def regenerate_invite(request, slug: str):
    classroom = get_object_or_404(Classroom, slug=slug, owner=request.user)
    classroom.invite_links.filter(is_active=True).update(is_active=False)
    InviteLink.objects.create(classroom=classroom)
    messages.success(request, "New invite link created.")
    return redirect("classroom:detail", slug=classroom.slug)
