# Enterprise Knowledge Intelligence & Advanced RAG Platform

A modular Retrieval-Augmented Generation (RAG) application for asking grounded questions over an organisation's PDF, DOCX and TXT knowledge base.

## What it does
- Register and authenticate users with JWT.
- Upload documents and extract text.
- Split text into overlapping chunks and create semantic embeddings.
- Store document metadata and vectors in PostgreSQL with pgvector.
- Retrieve relevant passages for a question.
- Generate an answer from retrieved context through an OpenAI-compatible chat endpoint.
- Return source citations and persist conversation history.
- Delete documents and their indexed chunks.

> This is an engineering portfolio project and a development baseline, not a production-certified enterprise product. Review security, privacy, tenancy, migrations, observability and load behaviour before real deployment.

## Architecture

```text
Browser / API client
       |
    FastAPI
       |---- JWT authentication
       |---- Document ingestion: PDF/DOCX/TXT -> text -> chunks
       |                                  |
       |                             Embedding model
       |                                  |
       |----------------------------- PostgreSQL + pgvector
       |
       |---- Question -> query embedding -> vector retrieval
                                      |
                               Retrieved passages
                                      |
                         OpenAI-compatible LLM endpoint
                                      |
                          Answer + source references
```

## Stack and rationale
- **FastAPI**: typed request/response contracts and generated OpenAPI docs.
- **PostgreSQL + pgvector**: relational metadata and vector similarity search in one datastore.
- **SQLAlchemy 2**: explicit database models and session management.
- **Sentence Transformers (`all-MiniLM-L6-v2`)**: local 384-dimensional embeddings; no paid embedding API required.
- **OpenAI-compatible chat API**: supports hosted endpoints and local servers such as Ollama when configured.
- **Docker Compose**: reproducible local database and application environment.

## Quick start

### 1. Configure environment
```bash
cp .env.example .env
```
On Windows PowerShell:
```powershell
Copy-Item .env.example .env
```
Change `JWT_SECRET_KEY` and the initial admin password before exposing the service.

### 2. Start
```bash
docker compose up --build
```
API: http://localhost:8000  
Swagger: http://localhost:8000/docs  
Health: http://localhost:8000/health

The first startup downloads the embedding model and may take a few minutes.

### 3. Sign in
Default development credentials:
- Email: `admin@example.com`
- Password: `ChangeMe123!`

Change these values in `.env` before use beyond local development.

### 4. Use the API
1. `POST /auth/login` with form fields `username` (email) and `password`.
2. Copy the returned access token.
3. Click **Authorize** in Swagger and enter `Bearer <token>`.
4. Upload a PDF/DOCX/TXT using `POST /documents`.
5. Ask a question using `POST /chat/ask`.

## Local development without Docker
Install PostgreSQL with pgvector, create a database, set `DATABASE_URL`, then:
```bash
python -m venv .venv
# activate the environment
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## Tests
```bash
pip install -r requirements-dev.txt
pytest -q
```
The included unit tests cover chunking and API schema basics. They do not replace database-backed integration or load tests.

## Important limitations / next engineering milestones
- Database tables are created at startup for this learning baseline; add Alembic migrations before evolving schemas.
- Ingestion currently runs synchronously in the request lifecycle; move it to a durable background worker/queue for large documents.
- Add organisation-level tenancy and role-based access controls before multi-customer use.
- Add rate limiting, upload quotas, malware scanning, content-type validation and secrets management.
- Add hybrid retrieval, reranking, evaluation datasets and prompt-injection-resistant document handling.
- Add structured tracing, metrics, audit logs, backup/restore and load tests.
- Configure a real LLM endpoint for generated answers. If absent, the API returns an extractive fallback based on retrieved passages.

## Repository placement
`ai-engineering/enterprise-knowledge-intelligence-rag/`
