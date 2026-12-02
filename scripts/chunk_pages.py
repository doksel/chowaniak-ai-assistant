import json
from pathlib import Path
from urllib.parse import urlparse

PAGES_PATH = Path("data/pages.json")
CHUNKS_PATH = Path("data/chunks.json")

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200


def page_slug(url: str) -> str:
    # "https://.../uk/page/contacts" → "contacts", главная → "uk"
    return urlparse(url).path.rstrip("/").split("/")[-1]


def overlap_tail(lines: list[str]) -> list[str]:
    # Последние строки chunk'а, которые влезают в CHUNK_OVERLAP
    tail: list[str] = []
    for line in reversed(lines):
        if len("\n".join([line, *tail])) > CHUNK_OVERLAP:
            break
        tail.insert(0, line)
    return [] if tail == lines else tail


def split_into_chunks(text: str) -> list[str]:
    chunks: list[str] = []
    current: list[str] = []

    for line in text.splitlines():
        if current and len("\n".join([*current, line])) > CHUNK_SIZE:
            chunks.append("\n".join(current))
            current = overlap_tail(current)
        current.append(line)

    if current:
        chunks.append("\n".join(current))
    return chunks


def build_chunks(pages: list[dict]) -> list[dict]:
    chunks = []
    for page in pages:
        for index, text in enumerate(split_into_chunks(page["text"])):
            chunks.append({
                "id": f"{page_slug(page['url'])}-{index}",
                "url": page["url"],
                "title": page["title"],
                "lang": "uk",
                "text": text,
            })
    return chunks


if __name__ == "__main__":
    pages = json.loads(PAGES_PATH.read_text(encoding="utf-8"))
    chunks = build_chunks(pages)
    CHUNKS_PATH.write_text(json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8")

    lengths = [len(chunk["text"]) for chunk in chunks]
    print(f"Pages: {len(pages)}  Chunks: {len(chunks)}")
    print(f"Chunk length: min={min(lengths)}  avg={sum(lengths) // len(lengths)}  max={max(lengths)}")
    print(f"Saved → {CHUNKS_PATH}")
    