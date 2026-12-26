from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models import DocumentChunk, Document


def retrieve(db: Session, owner_id: int, query_vector: list[float], top_k: int):
    distance = DocumentChunk.embedding.cosine_distance(query_vector)
    stmt = (
        select(DocumentChunk, Document, distance.label("distance"))
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(DocumentChunk.owner_id == owner_id)
        .order_by(distance)
        .limit(top_k)
    )
    rows = db.execute(stmt).all()
    results = []
    for chunk, document, dist in rows:
        results.append({
            "chunk": chunk,
            "document": document,
            "similarity": max(0.0, 1.0 - float(dist))
        })
    return results
