from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect

from classroom.models import Classroom
from content.forms import DocumentUploadForm
from content.tasks import process_document


@login_required
def upload_document(request, slug: str):
    classroom = get_object_or_404(Classroom, slug=slug)
    if classroom.owner_id != request.user.id:
        return HttpResponseForbidden("Not allowed")

    form = DocumentUploadForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        doc = form.save(commit=False)
        doc.classroom = classroom
        doc.uploaded_by = request.user
        doc.file_type = doc.detect_type()
        doc.save()
        process_document.delay(doc.id)
    return redirect("classroom:detail", slug=slug)
