from django.contrib.auth.decorators import login_required
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST

from analytics_app.models import FocusEvent
from classroom.models import Classroom, Enrollment


@require_POST
@login_required
def capture_focus_event(request):
    classroom_id = request.POST.get("classroom_id")
    event_type = request.POST.get("event_type")
    context = request.POST.get("context", FocusEvent.Context.PRACTICE)
    if not classroom_id or event_type not in {FocusEvent.EventType.BLUR, FocusEvent.EventType.HIDDEN, FocusEvent.EventType.RETURN}:
        return HttpResponseBadRequest("Invalid payload")

    classroom = get_object_or_404(Classroom, id=classroom_id)
    if request.user.is_student and not Enrollment.objects.filter(classroom=classroom, student=request.user).exists():
        return HttpResponseBadRequest("Not enrolled")

    FocusEvent.objects.create(student=request.user, classroom=classroom, event_type=event_type, context=context)
    return JsonResponse({"ok": True})
