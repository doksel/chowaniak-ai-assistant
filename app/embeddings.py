import ollama

from app.config import settings
from app.errors import AIServiceError, AIServiceUnavailableError


def document_prompt(title: str, text: str) -> str:
    return f"title: {title or 'none'} | text: {text}"


def query_prompt(query: str) -> str:
    return f"task: search result | query: {query}"


def embed(texts: list[str]) -> list[list[float]]:
    try:
        response = ollama.embed(model=settings.embedding_model, input=texts)
    except ConnectionError as error:
        raise AIServiceUnavailableError("Embedding service is unreachable") from error
    except ollama.ResponseError as error:
        raise AIServiceError(f"Embedding service error: {error}") from error
    return response.embeddings