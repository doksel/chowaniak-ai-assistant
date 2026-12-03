import logging

from fastapi import FastAPI, HTTPException

from app.config import settings
from app.errors import AIServiceError, AIServiceUnavailableError
from app.rag import answer
from app.schemas import ChatRequest, ChatResponse

logger = logging.getLogger(__name__)

app = FastAPI(title="Chowaniak AI Assistant", version="0.2.0")


@app.get("/health")
async def health():
    return {"status": "ok", "model": settings.llm_model}


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    try:
        result = await answer(request.question)
    except AIServiceUnavailableError:
        logger.exception("AI service unavailable")
        raise HTTPException(status_code=503, detail="Assistant is temporarily unavailable")
    except AIServiceError:
        logger.exception("AI service error")
        raise HTTPException(status_code=502, detail="Assistant request failed")

    return ChatResponse(answer=result["answer"], sources=result["sources"])