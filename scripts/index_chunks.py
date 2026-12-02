import json
from pathlib import Path

from app.embeddings import document_prompt, embed
from app.vector_store import get_collection

CHUNKS_PATH = Path("data/chunks.json")
BATCH_SIZE = 32


def batched(items: list, size: int):
    for start in range(0, len(items), size):
        yield items[start : start + size]


def index_chunks() -> None:
    chunks = json.loads(CHUNKS_PATH.read_text(encoding="utf-8"))
    collection = get_collection()

    # Полная пересборка: удаляем старые chunks, чтобы не остались куски удалённых страниц
    existing_ids = collection.get(include=[])["ids"]
    if existing_ids:
        collection.delete(ids=existing_ids)

    for batch in batched(chunks, BATCH_SIZE):
        collection.upsert(
            ids=[chunk["id"] for chunk in batch],
            documents=[chunk["text"] for chunk in batch],
            embeddings=embed([document_prompt(chunk["title"], chunk["text"]) for chunk in batch]),
            metadatas=[{"url": chunk["url"], "title": chunk["title"], "lang": chunk["lang"]} for chunk in batch],
        )
        print(f"indexed {collection.count()}/{len(chunks)}")


if __name__ == "__main__":
    index_chunks()