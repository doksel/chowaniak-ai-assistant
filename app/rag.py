import asyncio
from datetime import date

from app.llm import complete
from app.prompts import SYSTEM_PROMPT, build_user_message
from app.search import search

TOP_K = 8


async def answer(question: str) -> dict:
    chunks = await asyncio.to_thread(search, question, TOP_K)

    system = SYSTEM_PROMPT.format(today=date.today().isoformat())
    text = await complete(system, build_user_message(question, chunks))

    return {"answer": text, "sources": chunks}