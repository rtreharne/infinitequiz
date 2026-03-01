from django.shortcuts import redirect, render


def home(request):
    if request.user.is_authenticated:
        if request.user.is_teacher:
            return redirect("classroom:teacher_dashboard")
        return redirect("quiz:student_dashboard")
    return render(request, "core/home.html")
