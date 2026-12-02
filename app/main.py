from fastapi import FastAPI

from app.config import settings

app = FastAPI(title="Chowaniak AI Assistant", version="0.1.0")


@app.get("/health")
async def health():
    return {"status": "ok", "model": settings.llm_model}
