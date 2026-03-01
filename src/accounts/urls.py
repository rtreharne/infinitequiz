from django.urls import path

from accounts import views

app_name = "accounts"

urlpatterns = [
    path("register/", views.teacher_register, name="teacher_register"),
    path("login/", views.teacher_login, name="teacher_login"),
    path("logout/", views.logout_view, name="logout"),
    path("join/<str:token>/", views.request_student_magic_link, name="student_magic_request"),
    path("magic/<str:token>/", views.verify_student_magic_link, name="student_magic_verify"),
]
