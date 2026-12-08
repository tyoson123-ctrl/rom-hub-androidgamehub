import base64
import html as html_lib
import re
from pathlib import PurePosixPath
from urllib.parse import parse_qs, unquote, urljoin, urlparse

from rom_hub_sdk import FetchFile, FetchPlan, ImportProvider, SearchResult

BASE_URL = "https://www.androidgamehub.com"

DL_BTN_RE = re.compile(
    r'<a\b[^>]*class="[^"]*\b(?:dl-btn|download-btn|btn-download)\b[^"]*"[^>]*>',
    re.IGNORECASE,
)
HREF_RE = re.compile(r'href="([^"]+)"', re.IGNORECASE)
FILENAME_ROW_RE = re.compile(
    r'<span\s+class="label">\s*File\s*Name:\s*</span>\s*<span\s+class="value">([^<]+)</span>',
    re.IGNORECASE,
)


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


class Importer(ImportProvider):
    def plan(self, result: SearchResult) -> FetchPlan:
        page_url = result.url or urljoin(f"{BASE_URL}/", result.source_id.lstrip("/"))

        response = self.ctx.http.get(page_url)
        if response.status_code != 200:
            raise RuntimeError(f"Failed to fetch game page (HTTP {response.status_code})")
        page_html = response.text

        btn_match = DL_BTN_RE.search(page_html)
        href_match = HREF_RE.search(btn_match.group(0)) if btn_match else None
        if not href_match:
            raise RuntimeError(f"No download button found on {page_url}")

        href = urljoin(page_url, html_lib.unescape(href_match.group(1)))
        query = parse_qs(urlparse(href).query)

        if "url" in query and query["url"]:
            file_url = _decode_b64_url(query["url"][0])
            if not file_url:
                raise RuntimeError(f"Failed to decode download URL on {page_url}")
        else:
            file_url = href

        url_filename = unquote(PurePosixPath(urlparse(file_url).path).name)
        fn_match = FILENAME_ROW_RE.search(page_html)
        page_filename = html_lib.unescape(fn_match.group(1).strip()) if fn_match else None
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
