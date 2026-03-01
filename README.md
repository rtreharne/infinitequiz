# InfiniteQuiz

Dockerized Django quiz platform with:

- Teacher accounts (email/password) with domain restriction
- Student class join through magic links and domain restriction
- Document ingestion (`.txt`, `.docx`, `.pptx`, text PDF)
- Chunking + OpenAI embeddings + pgvector storage
- Celery background processing for content analysis/objective extraction
- On-demand MCQ generation with class-level question reuse
- Infinite practice mode with immediate feedback
- Exam mode unlock gated by coverage + accuracy
- Focus tracking and always-visible metrics

## Quick start

1. Copy env file:

```bash
cp .env.example .env
```

2. Set `OPENAI_API_KEY` in `.env`.
3. Start stack:

```bash
docker compose up --build
```

4. Open `http://localhost:8000`.

## Local (without Docker)

```bash
python -m pip install -r requirements.txt
python src/manage.py migrate
python src/manage.py runserver
```

Use `USE_SQLITE=1` for a local SQLite run:

```bash
USE_SQLITE=1 python src/manage.py migrate
```
