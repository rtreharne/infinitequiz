from django.urls import path

from classroom import views

app_name = "classroom"

urlpatterns = [
    path("", views.teacher_dashboard, name="teacher_dashboard"),
    path("new/", views.classroom_create, name="create"),
    path("<slug:slug>/", views.classroom_detail, name="detail"),
    path("<slug:slug>/edit/", views.classroom_edit, name="edit"),
    path("<slug:slug>/invite/regenerate/", views.regenerate_invite, name="invite_regenerate"),
]
