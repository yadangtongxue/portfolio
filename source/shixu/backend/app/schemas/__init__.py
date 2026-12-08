"""请求/响应数据契约（Pydantic）。"""
from typing import List, Optional
from pydantic import BaseModel, Field


class AnswerItem(BaseModel):
    id: int
    choice: int


class QuizSubmit(BaseModel):
    uid: str = Field(..., min_length=1, max_length=64)
    answers: List[AnswerItem]


class QARequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=200)
    uid: Optional[str] = None


class NoteCreate(BaseModel):
    uid: str
    termId: Optional[int] = None
    content: str = Field(..., min_length=1, max_length=500)


class CheckinRequest(BaseModel):
    uid: str


class UserInit(BaseModel):
    uid: str
    nickname: Optional[str] = "访客"
