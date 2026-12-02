import time
from pathlib import Path
from urllib.parse import urlparse

import httpx

from scripts.fetch_sitemap import get_selected_urls

RAW_DIR = Path("data/raw")
HEADERS = {"User-Agent": "chowaniak-ai-assistant (learning project)"}
DELAY_SECONDS = 1.0


def url_to_filename(url: str) -> str:
    # "/uk/page/contacts" → "uk__page__contacts.html"
    slug = urlparse(url).path.strip("/").replace("/", "__")
    return f"{slug}.html"


def download_pages(urls: list[str]) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    with httpx.Client(headers=HEADERS, timeout=30, follow_redirects=True) as client:
        for url in urls:
            path = RAW_DIR / url_to_filename(url)

            if path.exists():
                print(f"skip   {url}")
                continue

            response = client.get(url)
            if response.status_code != 200:
                print(f"FAIL   {response.status_code} {url}")
                continue

            path.write_text(response.text, encoding="utf-8")
            print(f"saved  {url}")
            time.sleep(DELAY_SECONDS)


if __name__ == "__main__":
    download_pages(get_selected_urls())