import ollama

from app.config import settings


def document_prompt(title: str, text: str) -> str:
    return f"title: {title or 'none'} | text: {text}"


def query_prompt(query: str) -> str:
    return f"task: search result | query: {query}"


def embed(texts: list[str]) -> list[list[float]]:
    response = ollama.embed(model=settings.embedding_model, input=texts)
    return response.embeddings