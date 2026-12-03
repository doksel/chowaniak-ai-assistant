import asyncio
import re
from datetime import date

from app.llm import complete
from app.prompts import SYSTEM_PROMPT, build_user_message
from app.search import search

TOP_K = 8
CITATION_PATTERN = re.compile(r"\[(\d+)\]")


def cited_sources(answer_text: str, chunks: list[dict]) -> list[dict]:
    cited_numbers = {int(number) for number in CITATION_PATTERN.findall(answer_text)}
    sources: list[dict] = []
    seen_urls: set[str] = set()

    for number, chunk in enumerate(chunks, start=1):
        if number in cited_numbers and chunk["url"] not in seen_urls:
            seen_urls.add(chunk["url"])
            sources.append({"title": chunk["title"], "url": chunk["url"]})
    return sources


async def answer(question: str) -> dict:
    chunks = await asyncio.to_thread(search, question, TOP_K)

    system = SYSTEM_PROMPT.format(today=date.today().isoformat())
    text = await complete(system, build_user_message(question, chunks))

    return {"answer": text, "sources": cited_sources(text, chunks), "chunks": chunks}