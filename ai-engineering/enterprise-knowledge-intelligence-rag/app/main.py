from pathlib import Path
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session
from pgvector.sqlalchemy import Vector
from sqlalchemy import text

from app.config import settings
from app.database import Base, engine, get_db
from app.models import User, Document, DocumentChunk, Conversation, Message
from app.security import hash_password, verify_password, create_access_token, get_current_user
from app.schemas import TokenResponse, DocumentResponse, AskRequest, AskResponse, SourceResponse
from app.ingestion import extract_text, chunk_text
from app.embeddings import embed_texts
from app.retrieval import retrieve
from app.generation import generate_answer

app = FastAPI(title=settings.app_name, version="0.1.0",
              description="Document-grounded enterprise knowledge assistant.")


@app.on_event("startup")
def startup():
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(bind=engine)
    with next(get_db()) as db:
        existing = db.scalar(select(User).where(User.email == settings.admin_email))
        if existing is None:
            db.add(User(email=settings.admin_email, hashed_password=hash_password(settings.admin_password)))
            db.commit()


@app.get("/health")
def health():
    return {"status": "ok", "environment": settings.environment}


@app.post("/auth/login", response_model=TokenResponse)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == form.username))
    if not user or not verify_password(form.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    return TokenResponse(access_token=create_access_token(user.email))


@app.get("/auth/me")
def me(user: User = Depends(get_current_user)):
    return {"id": user.id, "email": user.email}


@app.post("/documents", response_model=DocumentResponse, status_code=201)
async def upload_document(file: UploadFile = File(...), db: Session = Depends(get_db),
                          user: User = Depends(get_current_user)):
    filename = Path(file.filename or "upload").name
    if Path(filename).suffix.lower() not in {".pdf", ".docx", ".txt"}:
        raise HTTPException(status_code=415, detail="Only PDF, DOCX and TXT files are supported")
    raw = await file.read()
    if not raw or len(raw) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File must be non-empty and at most 20 MB")
    try:
        text_content = extract_text(filename, raw)
        chunks = chunk_text(text_content)
        vectors = embed_texts(chunks)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Document processing failed: {exc}")
    doc = Document(owner_id=user.id, filename=filename,
                   content_type=file.content_type or "application/octet-stream")
    db.add(doc)
    db.flush()
    db.add_all([
        DocumentChunk(document_id=doc.id, owner_id=user.id, chunk_index=i,
                      content=chunk, embedding=vector)
        for i, (chunk, vector) in enumerate(zip(chunks, vectors))
    ])
    db.commit()
    db.refresh(doc)
    return doc


@app.get("/documents", response_model=list[DocumentResponse])
def list_documents(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.scalars(select(Document).where(Document.owner_id == user.id).order_by(Document.created_at.desc())).all()


@app.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: int, db: Session = Depends(get_db),
                    user: User = Depends(get_current_user)):
    doc = db.scalar(select(Document).where(Document.id == document_id, Document.owner_id == user.id))
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    db.delete(doc)
    db.commit()


@app.post("/chat/ask", response_model=AskResponse)
async def ask(request: AskRequest, db: Session = Depends(get_db),
              user: User = Depends(get_current_user)):
    if request.conversation_id:
        conversation = db.scalar(select(Conversation).where(
            Conversation.id == request.conversation_id, Conversation.owner_id == user.id))
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
    else:
        conversation = Conversation(owner_id=user.id, title=request.question[:80])
        db.add(conversation)
        db.flush()

    query_vector = embed_texts([request.question])[0]
    matches = retrieve(db, user.id, query_vector, settings.top_k)
    answer = await generate_answer(request.question, matches)
    db.add_all([
        Message(conversation_id=conversation.id, role="user", content=request.question),
        Message(conversation_id=conversation.id, role="assistant", content=answer)
    ])
    db.commit()
    sources = [
        SourceResponse(document_id=m["document"].id, filename=m["document"].filename,
                       chunk_id=m["chunk"].id, excerpt=m["chunk"].content[:500],
                       similarity=round(m["similarity"], 4))
        for m in matches
    ]
    return AskResponse(conversation_id=conversation.id, answer=answer, sources=sources)


@app.get("/conversations")
def list_conversations(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    conversations = db.scalars(
        select(Conversation).where(Conversation.owner_id == user.id).order_by(Conversation.created_at.desc())
    ).all()
    return [{"id": c.id, "title": c.title, "created_at": c.created_at} for c in conversations]


@app.get("/conversations/{conversation_id}/messages")
def conversation_messages(conversation_id: int, db: Session = Depends(get_db),
                          user: User = Depends(get_current_user)):
    conversation = db.scalar(select(Conversation).where(
        Conversation.id == conversation_id, Conversation.owner_id == user.id))
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    messages = db.scalars(
        select(Message).where(Message.conversation_id == conversation_id).order_by(Message.created_at, Message.id)
    ).all()
    return [{"id": m.id, "role": m.role, "content": m.content, "created_at": m.created_at} for m in messages]
