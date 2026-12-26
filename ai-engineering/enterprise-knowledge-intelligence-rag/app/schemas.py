from pydantic import BaseModel, EmailStr, Field
from datetime import datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    id: int
    email: EmailStr
    class Config:
        from_attributes = True


class DocumentResponse(BaseModel):
    id: int
    filename: str
    content_type: str
    created_at: datetime
    class Config:
        from_attributes = True


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=4000)
    conversation_id: int | None = None


class SourceResponse(BaseModel):
    document_id: int
    filename: str
    chunk_id: int
    excerpt: str
    similarity: float


class AskResponse(BaseModel):
    conversation_id: int
    answer: str
    sources: list[SourceResponse]
