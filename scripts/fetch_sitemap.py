from collections import Counter
from urllib.parse import urlparse
from xml.etree import ElementTree

import httpx

from app.config import settings

SITEMAP_URL = f"{settings.site_base_url}/sitemap.xml"
NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}

INCLUDED_TYPES = {"(home)", "page", "lp"}
EXCLUDED_SLUGS = {
    "ostrze-enie-o-u-ywaniu-plikow-cookies-w-serwisie",
    "formularz-rejestracyjny",
    "polityka-prywatnosci",
    # Broken URLs in sitemap.xml: 404 (page renamed) and 500 (server error)
    "przygotowanie-do-egzaminu-osmoklasisty-w-krakowie",
    "przygotowanie-do-matury-i-egzaminu-osmoklasisty-w-krakowie",
}

# Pages from the site menu that are not in sitemap.xml
EXTRA_PATHS = [
    "/uk/page/zerowka",
    "/uk/page/nauka-jezyka-angielskiego-na-malcie",
    "/uk/page/studia-na-slowacji",
    "/uk/page/regulamin-egzaminow-telc-z-jezyka-polskiego-organizowanych-przez-centrum-edukacyjne-chowaniak",
    "/uk/page/przygotowanie-do-egzaminu-osmoklasisty",
]


def page_type(url: str) -> str:
    # "/uk/page/contacts" → ["uk", "page", "contacts"] → "page"
    parts = urlparse(url).path.strip("/").split("/")
    return parts[1] if len(parts) > 1 else "(home)"


def is_useful(url: str) -> bool:
    if not url.startswith(f"{settings.site_base_url}/uk"):
        return False
    if page_type(url) not in INCLUDED_TYPES:
        return False
    slug = urlparse(url).path.rstrip("/").split("/")[-1]
    return slug not in EXCLUDED_SLUGS


def fetch_sitemap_urls() -> list[str]:
    response = httpx.get(
        SITEMAP_URL,
        timeout=30,
        headers={"User-Agent": "chowaniak-ai-assistant (learning project)"},
    )
    response.raise_for_status()

    root = ElementTree.fromstring(response.content)
    return [loc.text.strip() for loc in root.findall("sm:url/sm:loc", NS) if loc.text]


def get_selected_urls() -> list[str]:
    selected = [url for url in fetch_sitemap_urls() if is_useful(url)]
    extra = [f"{settings.site_base_url}{path}" for path in EXTRA_PATHS]
    return sorted(set(selected + extra))


if __name__ == "__main__":
    selected = get_selected_urls()
    print(f"Selected: {len(selected)}\n")

    for kind, count in Counter(page_type(url) for url in selected).most_common():
        print(f"{kind:10} {count}")
    print()

    for url in selected:
        print(url)
