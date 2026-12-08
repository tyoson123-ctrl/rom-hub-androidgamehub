import base64
from pathlib import PurePosixPath
from urllib.parse import parse_qs, unquote, urljoin, urlparse

from bs4 import BeautifulSoup
from rom_hub_sdk import FetchFile, FetchPlan, ImportProvider, SearchResult

BASE_URL = "https://www.androidgamehub.com"


def _decode_b64_url(value: str) -> str | None:
    """Decode the site's Base64-encoded `url` query parameter."""
    cleaned = value.strip().replace(" ", "+").replace("-", "+").replace("_", "/")
    remainder = len(cleaned) % 4
    if remainder == 1:
        return None
    if remainder:
        cleaned += "=" * (4 - remainder)
    try:
        decoded = base64.b64decode(cleaned).decode("utf-8").strip()
    except Exception:
        return None
    return decoded if decoded.startswith("https://") else None


def _extract_filename_from_page(soup: BeautifulSoup) -> str | None:
    """Read the `File Name:` row from `.info-grid` if present."""
    for row in soup.select(".info-grid .info-row"):
        label = row.select_one(".label")
        value = row.select_one(".value")
        if label and value and label.get_text(strip=True).lower().startswith("file name"):
            name = value.get_text(strip=True)
            if name:
                return name
    return None


class Importer(ImportProvider):
    def plan(self, result: SearchResult) -> FetchPlan:
        page_url = result.url or urljoin(f"{BASE_URL}/", result.source_id.lstrip("/"))

        response = self.ctx.http.get(page_url)
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        btn = soup.select_one("a.dl-btn[href], a.download-btn[href], a.btn-download[href]")
        if not btn or not btn.get("href"):
            raise RuntimeError(f"No download button found on {page_url}")

        href = urljoin(page_url, btn["href"])
        parsed_href = urlparse(href)
        query = parse_qs(parsed_href.query)

        # Unwrap `/p/downloading-your-game_*.html?url=<base64>`
        if "url" in query and query["url"]:
            file_url = _decode_b64_url(query["url"][0])
            if not file_url:
                raise RuntimeError(f"Failed to decode download URL on {page_url}")
        else:
            # Fallback if a page links directly to the archive
            file_url = href

        # Prefer the real filename from the URL path, falling back to the page metadata
        url_filename = unquote(PurePosixPath(urlparse(file_url).path).name)
        page_filename = _extract_filename_from_page(soup)
        filename = url_filename or page_filename or f"{result.title}.zip"

        return FetchPlan(
            files=[
                FetchFile(
                    url=file_url,
                    filename=filename,
                    headers={"Referer": f"{BASE_URL}/"},
                )
            ]
        )
