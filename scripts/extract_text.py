import json
from pathlib import Path

from bs4 import BeautifulSoup

from app.config import settings

RAW_DIR = Path("data/raw")
PAGES_PATH = Path("data/pages.json")

# Теги внутри <main>, в которых нет полезного текста
NOISE_TAGS = ["script", "style", "noscript", "svg", "iframe", "form", "nav"]
# Блочные теги: между ними ставим перенос строки, внутри — склеиваем через пробел
BLOCK_TAGS = ["p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "article", "button", "dt", "dd"]
BLOCK_BREAK = "\x00"  # временный маркер границы блока, в обычном тексте не встречается
MIN_TEXT_LENGTH = 100  # страницы короче — это формы или пустые страницы


def filename_to_url(path: Path) -> str:
    # "uk__page__contacts.html" → "https://.../uk/page/contacts"
    return f"{settings.site_base_url}/{path.stem.replace('__', '/')}"


def extract_page(html: str) -> tuple[str, str]:
    soup = BeautifulSoup(html, "html.parser")

    title_tag = soup.find("h1") or soup.title
    title = title_tag.get_text(" ", strip=True).split(" - ")[0].strip() if title_tag else ""

    main = soup.find("main") or soup.body
    for tag in main.find_all(NOISE_TAGS):
        tag.decompose()

    for br in main.find_all("br"):
        br.replace_with(" ")

    for tag in main.find_all(BLOCK_TAGS):
        tag.insert_before(BLOCK_BREAK)
        tag.insert_after(BLOCK_BREAK)

    blocks = (" ".join(part.split()) for part in main.get_text().split(BLOCK_BREAK))
    text = "\n".join(block for block in blocks if block)

    return title, text


def extract_all() -> list[dict]:
    pages = []
    for path in sorted(RAW_DIR.glob("*.html")):
        title, text = extract_page(path.read_text(encoding="utf-8"))

        if len(text) < MIN_TEXT_LENGTH:
            print(f"skip (too short: {len(text)})  {path.name}")
            continue

        pages.append({"url": filename_to_url(path), "title": title, "text": text})
    return pages


if __name__ == "__main__":
    pages = extract_all()
    PAGES_PATH.write_text(json.dumps(pages, ensure_ascii=False, indent=2), encoding="utf-8")

    for page in sorted(pages, key=lambda p: len(p["text"])):
        print(f"{len(page['text']):>6}  {page['title'][:60]}")
    print(f"\nSaved {len(pages)} pages → {PAGES_PATH}")
