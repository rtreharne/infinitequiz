from pathlib import Path

from django.conf import settings
from django.db import models

try:
    from pgvector.django import VectorField
except Exception:  # pragma: no cover
    class VectorField(models.JSONField):  # type: ignore[misc,override]
        pass


def upload_to_document(instance, filename: str) -> str:
    return f"classroom_{instance.classroom_id}/{filename}"


class Document(models.Model):
    class ProcessingState(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        COMPLETE = "complete", "Complete"
        FAILED = "failed", "Failed"

    class FileType(models.TextChoices):
        TXT = "txt", "TXT"
        DOCX = "docx", "DOCX"
        PPTX = "pptx", "PPTX"
        PDF = "pdf", "PDF"

    classroom = models.ForeignKey("classroom.Classroom", on_delete=models.CASCADE, related_name="documents")
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="uploaded_documents")
    file = models.FileField(upload_to=upload_to_document)
    file_type = models.CharField(max_length=8, choices=FileType.choices)
    processing_state = models.CharField(max_length=16, choices=ProcessingState.choices, default=ProcessingState.PENDING)
    extracted_text = models.TextField(blank=True)
    error_message = models.TextField(blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return Path(self.file.name).name

    def detect_type(self) -> str:
        suffix = Path(self.file.name).suffix.lower().replace(".", "")
        if suffix not in {self.FileType.TXT, self.FileType.DOCX, self.FileType.PPTX, self.FileType.PDF}:
            raise ValueError("Unsupported file type.")
        return suffix


class Chunk(models.Model):
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="chunks")
    index = models.PositiveIntegerField()
    text = models.TextField()
    token_count = models.PositiveIntegerField(default=0)
    embedding = VectorField(dimensions=1536, null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["index"]
        unique_together = ("document", "index")

    def __str__(self):
        return f"Chunk {self.index} for doc {self.document_id}"


class LearningObjective(models.Model):
    classroom = models.ForeignKey("classroom.Classroom", on_delete=models.CASCADE, related_name="learning_objectives")
    source_document = models.ForeignKey(Document, on_delete=models.SET_NULL, null=True, blank=True, related_name="learning_objectives")
    objective = models.TextField()
    keywords = models.JSONField(default=list, blank=True)
    confidence = models.DecimalField(max_digits=4, decimal_places=2, default=0.70)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.objective[:80]
