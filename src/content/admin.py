from django.contrib import admin

from content.models import Chunk, Document, LearningObjective


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("id", "classroom", "file_type", "processing_state", "uploaded_at")
    list_filter = ("processing_state", "file_type")


@admin.register(Chunk)
class ChunkAdmin(admin.ModelAdmin):
    list_display = ("document", "index", "token_count", "created_at")
    search_fields = ("document__file", "text")


@admin.register(LearningObjective)
class LearningObjectiveAdmin(admin.ModelAdmin):
    list_display = ("classroom", "objective", "confidence", "created_at")
    search_fields = ("objective",)
