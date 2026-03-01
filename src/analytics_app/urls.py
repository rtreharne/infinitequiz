from django.urls import path

from analytics_app import views

app_name = "analytics_app"

urlpatterns = [
    path("focus/", views.capture_focus_event, name="focus"),
]
