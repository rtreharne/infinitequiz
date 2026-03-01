from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from accounts.models import User
from classroom.models import Classroom
from content.models import Chunk, Document, LearningObjective
from content.tasks import process_document


@override_settings(OPENAI_API_KEY="")
class DocumentProcessingTests(TestCase):
    def test_txt_document_pipeline_creates_chunks_and_objectives(self):
        teacher = User.objects.create_user(
            email="teacher@liverpool.ac.uk",
            password="safe-password-123",
            role=User.Role.TEACHER,
        )
        classroom = Classroom.objects.create(owner=teacher, name="History", allowed_domains=["liverpool.ac.uk"])

        upload = SimpleUploadedFile("lesson.txt", b"History includes dates, events, and interpretation." * 30)
        document = Document.objects.create(
            classroom=classroom,
            uploaded_by=teacher,
            file=upload,
            file_type=Document.FileType.TXT,
        )

        process_document(document.id)
        document.refresh_from_db()

        self.assertEqual(document.processing_state, Document.ProcessingState.COMPLETE)
        self.assertGreater(Chunk.objects.filter(document=document).count(), 0)
        self.assertGreater(LearningObjective.objects.filter(classroom=classroom).count(), 0)
