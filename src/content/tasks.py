from celery import shared_task
from django.db import transaction
from django.utils import timezone

from content.models import Chunk, Document, LearningObjective
from content.services import chunk_text, embed_chunks, extract_text, infer_objectives, normalize_text


@shared_task
def process_document(document_id: int):
    document = Document.objects.select_related("classroom").get(pk=document_id)
    document.processing_state = Document.ProcessingState.PROCESSING
    document.error_message = ""
    document.save(update_fields=["processing_state", "error_message"])

    try:
        raw_text = extract_text(document.file.path, document.file_type)
        cleaned = normalize_text(raw_text)
        chunks = chunk_text(cleaned)
        embeddings = embed_chunks(chunks)
        objectives = infer_objectives(cleaned)

        with transaction.atomic():
            document.extracted_text = cleaned
            document.processing_state = Document.ProcessingState.COMPLETE
            document.processed_at = timezone.now()
            document.save(update_fields=["extracted_text", "processing_state", "processed_at"])

            Chunk.objects.filter(document=document).delete()
            bulk_chunks = []
            for idx, text in enumerate(chunks):
                vector = embeddings[idx] if idx < len(embeddings) else None
                bulk_chunks.append(
                    Chunk(
                        document=document,
                        index=idx,
                        text=text,
                        token_count=len(text.split()),
                        embedding=vector,
                        metadata={"source_file": document.file.name},
                    )
                )
            if bulk_chunks:
                Chunk.objects.bulk_create(bulk_chunks, batch_size=200)

            LearningObjective.objects.filter(classroom=document.classroom, source_document=document).delete()
            LearningObjective.objects.bulk_create(
                [
                    LearningObjective(
                        classroom=document.classroom,
                        source_document=document,
                        objective=item["objective"],
                        keywords=item.get("keywords", []),
                        confidence=item.get("confidence", 0.7),
                    )
                    for item in objectives
                ]
            )
    except Exception as exc:  # pragma: no cover
        document.processing_state = Document.ProcessingState.FAILED
        document.error_message = str(exc)
        document.save(update_fields=["processing_state", "error_message"])
        raise
