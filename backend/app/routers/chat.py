"""Chatbot API (public)."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..db import get_db
from ..services import catalogue, chat
from .assistant import _fees

router = APIRouter(prefix="/api/assistant", tags=["assistant"])


class Message(BaseModel):
    role: Literal["user", "assistant"]                      # "system" is never accepted from a client
    content: str = Field(min_length=1, max_length=1500)


class ChatIn(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=20)
    city: str = Field("", max_length=120)


@router.post("/chat")
def chat_reply(body: ChatIn, db: Session = Depends(get_db)):
    if body.messages[-1].role != "user" or len(body.messages[-1].content) > 500:
        raise HTTPException(400, "The last message must be your question, up to 500 characters")
    text, source = chat.reply(db, [m.model_dump() for m in body.messages], body.city.strip(), catalogue.load(db), _fees(db))
    return {"reply": text, "source": source}
