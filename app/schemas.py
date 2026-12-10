from pydantic import BaseModel, Field

from app.language import DEFAULT_LANGUAGE, Language


class ChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    # Язык страницы, на которой открыт виджет (/uk, /ru, польская без префикса).
    # Используется, только если язык вопроса не определяется по тексту («string», «Hello»).
    page_language: Language = DEFAULT_LANGUAGE


class Source(BaseModel):
    title: str
    url: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
    language: Language
    answered_from_sources: bool
