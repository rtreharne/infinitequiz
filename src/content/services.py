import json
import re
from collections import Counter
from pathlib import Path

from django.conf import settings
from openai import OpenAI
from pypdf import PdfReader
from docx import Document as DocxDocument
from pptx import Presentation


def extract_text(file_path: str, file_type: str) -> str:
    path = Path(file_path)
    if file_type == "txt":
        return path.read_text(encoding="utf-8", errors="ignore")
    if file_type == "docx":
        doc = DocxDocument(file_path)
        return "\n".join(paragraph.text for paragraph in doc.paragraphs if paragraph.text)
    if file_type == "pptx":
        pres = Presentation(file_path)
        texts: list[str] = []
        for slide in pres.slides:
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text:
                    texts.append(shape.text)
        return "\n".join(texts)
    if file_type == "pdf":
        reader = PdfReader(file_path)
        texts = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(texts)
    raise ValueError("Unsupported file type")


def normalize_text(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def chunk_text(text: str, chunk_size: int = 350, overlap: int = 50) -> list[str]:
    words = text.split()
    if not words:
        return []
    chunks: list[str] = []
    i = 0
    while i < len(words):
        piece = words[i : i + chunk_size]
        chunks.append(" ".join(piece))
        if i + chunk_size >= len(words):
            break
        i += max(1, chunk_size - overlap)
    return chunks


def _fallback_embedding(text: str, dim: int = 1536) -> list[float]:
    base = (sum(ord(ch) for ch in text[:5000]) % 1000) / 1000.0
    return [base] * dim


def embed_chunks(chunks: list[str]) -> list[list[float]]:
    if not chunks:
        return []
    if not settings.OPENAI_API_KEY:
        return [_fallback_embedding(c) for c in chunks]

    client = OpenAI(api_key=settings.OPENAI_API_KEY)
    response = client.embeddings.create(model=settings.OPENAI_EMBED_MODEL, input=chunks)
    return [item.embedding for item in response.data]


def _fallback_objectives(text: str, max_items: int = 8) -> list[dict]:
    terms = re.findall(r"[A-Za-z][A-Za-z\-]{3,}", text.lower())
    common = [word for word, _ in Counter(terms).most_common(max_items)]
    items: list[dict] = []
    for term in common:
        items.append(
            {
                "objective": f"Understand the concept of {term}",
                "keywords": [term],
                "confidence": 0.55,
            }
        )
    return items or [{"objective": "General comprehension of the provided material", "keywords": [], "confidence": 0.50}]


def infer_objectives(text: str) -> list[dict]:
    excerpt = text[:12000]
    if not settings.OPENAI_API_KEY:
        return _fallback_objectives(excerpt)

    client = OpenAI(api_key=settings.OPENAI_API_KEY)
    prompt = (
        "Extract concise learning objectives from this educational text. "
        "Return JSON array with items: objective (string), keywords (array), confidence (0-1). "
        "Keep 5-10 items.\n\nTEXT:\n"
        f"{excerpt}"
    )
    try:
        completion = client.chat.completions.create(
            model=settings.OPENAI_CHAT_MODEL,
            temperature=0.2,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": "You are an expert educational content analyst."},
                {"role": "user", "content": prompt},
            ],
        )
        raw = completion.choices[0].message.content or "{}"
        payload = json.loads(raw)
        items = payload.get("objectives", payload if isinstance(payload, list) else [])
        cleaned = []
        for item in items:
            if isinstance(item, dict) and item.get("objective"):
                cleaned.append(
                    {
                        "objective": str(item["objective"]).strip(),
                        "keywords": [str(k).strip() for k in item.get("keywords", []) if str(k).strip()],
                        "confidence": float(item.get("confidence", 0.7)),
                    }
                )
        return cleaned or _fallback_objectives(excerpt)
    except Exception:
        return _fallback_objectives(excerpt)
