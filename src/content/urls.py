from django.urls import path

from content import views

app_name = "content"

urlpatterns = [
    path("upload/<slug:slug>/", views.upload_document, name="upload"),
]
