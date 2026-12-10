import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.config import settings
from app.errors import AIServiceError, AIServiceUnavailableError
from app.rag import answer
from app.schemas import ChatRequest, ChatResponse

logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(title="Chowaniak AI Assistant", version="0.3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.get("/health")
async def health():
    return {"status": "ok", "model": settings.llm_model}


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    try:
        result = await answer(request.question, request.page_language)
    except AIServiceUnavailableError:
        logger.exception("AI service unavailable")
        raise HTTPException(status_code=503, detail="Assistant is temporarily unavailable")
    except AIServiceError:
        logger.exception("AI service error")
        raise HTTPException(status_code=502, detail="Assistant request failed")

    return ChatResponse(
        answer=result["answer"],
        sources=result["sources"],
        language=result["language"],
        answered_from_sources=result["answered_from_sources"],
    )


@app.get("/widget.js", include_in_schema=False)
async def widget_script() -> FileResponse:
    return FileResponse(STATIC_DIR / "widget.js", media_type="application/javascript")


@app.get("/demo", include_in_schema=False)
async def demo_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "demo.html")
