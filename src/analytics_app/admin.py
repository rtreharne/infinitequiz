from django.contrib import admin

from analytics_app.models import FocusEvent


@admin.register(FocusEvent)
class FocusEventAdmin(admin.ModelAdmin):
    list_display = ("student", "classroom", "event_type", "context", "created_at")
    list_filter = ("event_type", "context")
