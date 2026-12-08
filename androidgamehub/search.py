import html as html_lib
import re
from urllib.parse import urljoin

from rom_hub_sdk import SearchProvider, SearchResult

BASE_URL = "https://www.androidgamehub.com"

PLATFORM_HUBS: dict[str, str] = {
    "psvita": "/p/roms-vita-p1.html",
    "psp": "/p/free-download-psp-roms-android-gamehub.html",
    "ps1": "/p/roms-playstation-1-page-1.html",
    "ps2": "/p/playstation-2-ps2-roms-download-1.html",
    "ps3": "/p/playstation-3-ps3-roms-download-1.html",
    "xbox": "/p/roms-xbox-p1.html",
    "switch": "/p/roms-nintendo-switch-p1.html",
    "gamecube": "/p/roms-nintendo-gamecube-page-1.html",
    "n64": "/p/nd64roms.html",
    "gba": "/p/game-boy-advance-roms.html",
    "gbc": "/p/roms-gbc-p1.html",
    "3ds": "/p/nintendo-3ds-roms-download-decrypted.html",
    "nds": "/p/roms-nintendo-ds.html",
    "wii": "/p/nintendo-wii-roms-isos-download-free.html",
    "genesis": "/p/roms-sega-genesis-p1.html",
    "mame": "/p/roms-mame.html",
    "dreamcast": "/p/roms-sega-dreamcast-p1.html",
    "zxspectrum": "/p/roms-spectrum-p1.html",
}

PLATFORM_ALIASES: dict[str, str] = {
    "vita": "psvita",
    "playstationvita": "psvita",
    "playstationportable": "psp",
    "ppsspp": "psp",
    "psx": "ps1",
    "psone": "ps1",
    "playstation": "ps1",
    "playstation1": "ps1",
    "playstation2": "ps2",
    "playstation3": "ps3",
    "originalxbox": "xbox",
    "nintendoswitch": "switch",
    "ns": "switch",
    "gc": "gamecube",
    "gcn": "gamecube",
    "ngc": "gamecube",
    "nintendogamecube": "gamecube",
    "nintendo64": "n64",
    "gameboyadvance": "gba",
    "gameboycolor": "gbc",
    "nintendo3ds": "3ds",
    "ds": "nds",
    "nintendods": "nds",
    "nintendowii": "wii",
    "megadrive": "genesis",
    "md": "genesis",
    "segagenesis": "genesis",
    "segamegadrive": "genesis",
    "genesis": "genesis",
    "arcade": "mame",
    "dc": "dreamcast",
    "segadreamcast": "dreamcast",
    "spectrum": "zxspectrum",
    "zxs": "zxspectrum",
}

GD_BLOCK_RE = re.compile(r"(?:const|let|var)\s+gD\s*=\s*\{(.*?)\};", re.DOTALL)
GD_ENTRY_RE = re.compile(r'["\'][^"\']+["\']\s*:\s*\{([^}]+)\}')
TITLE_RE = re.compile(r'title\s*:\s*["\']([^"\']+)["\']')
POST_URL_RE = re.compile(r'postUrl\s*:\s*["\']([^"\']+)["\']')

CARD_RE = re.compile(r'<a\b[^>]*class="[^"]*\brom-card\b[^"]*"[^>]*>', re.IGNORECASE)
HREF_RE = re.compile(r'href="([^"]+)"', re.IGNORECASE)
DATA_NAME_RE = re.compile(r'data-name="([^"]+)"', re.IGNORECASE)
PAGINATION_BLOCK_RE = re.compile(
    r'<div[^>]*id="pagination"[^>]*>(.*?)</div>', re.DOTALL | re.IGNORECASE
)


def _normalize_platform(platform: str | None) -> str | None:
    if not platform:
        return None
    key = re.sub(r"[\s_\-]+", "", platform.strip().lower())
    key = PLATFORM_ALIASES.get(key, key)
    return key if key in PLATFORM_HUBS else None


def _matches_query(title: str, query_words: list[str]) -> bool:
    if not query_words:
        return True
    title_lower = title.lower()
    return all(word in title_lower for word in query_words)


def _extract_games_from_html(page_html: str, platform_slug: str) -> list[dict]:
    games: list[dict] = []

    gd_match = GD_BLOCK_RE.search(page_html)
    if gd_match:
        for entry_match in GD_ENTRY_RE.finditer(gd_match.group(1)):
            body = entry_match.group(1)
            title_m = TITLE_RE.search(body)
            url_m = POST_URL_RE.search(body)
            if not title_m or not url_m:
                continue

            games.append(
                {
                    "title": html_lib.unescape(title_m.group(1)),
                    "url": urljoin(BASE_URL, html_lib.unescape(url_m.group(1))),
                    "platform": platform_slug,
                }
            )
        if games:
            return games

    for card_match in CARD_RE.finditer(page_html):
        tag = card_match.group(0)
        href_m = HREF_RE.search(tag)
        name_m = DATA_NAME_RE.search(tag)
        if not href_m or not name_m:
            continue
        games.append(
            {
                "title": html_lib.unescape(name_m.group(1)),
                "url": urljoin(BASE_URL, html_lib.unescape(href_m.group(1))),
                "platform": platform_slug,
            }
        )
    return games


def _extract_pagination_urls(page_html: str, current_url: str) -> list[str]:
    block = PAGINATION_BLOCK_RE.search(page_html)
    if not block:
        return []
    urls: list[str] = []
    for href_m in HREF_RE.finditer(block.group(1)):
        href = urljoin(BASE_URL, html_lib.unescape(href_m.group(1)))
        if href != current_url and href not in urls:
            urls.append(href)
    return urls


class Search(SearchProvider):
    def search(
        self,
        query: str,
        platform: str | None,
        limit: int,
    ) -> list[SearchResult]:
        query_words = [w for w in query.strip().lower().split() if w]
        results: list[SearchResult] = []
        seen_urls: set[str] = set()

        target_platform = _normalize_platform(platform)
        if platform and not target_platform:
            return []

        hubs_to_scan = (
            [(target_platform, PLATFORM_HUBS[target_platform])]
            if target_platform
            else list(PLATFORM_HUBS.items())
        )
        max_extra_pages = 10 if target_platform else 3

        for plat_slug, hub_path in hubs_to_scan:
            first_url = urljoin(BASE_URL, hub_path)
            resp = self.ctx.http.get(first_url)
            if resp.status_code != 200:
                continue

            pages_to_parse = [resp.text]
            for page_url in _extract_pagination_urls(resp.text, first_url)[:max_extra_pages]:
                page_resp = self.ctx.http.get(page_url)
                if page_resp.status_code == 200:
                    pages_to_parse.append(page_resp.text)

            for page_html in pages_to_parse:
                for game in _extract_games_from_html(page_html, plat_slug):
                    if not _matches_query(game["title"], query_words):
                        continue
                    if game["url"] in seen_urls:
                        continue

                    seen_urls.add(game["url"])
                    source_id = game["url"].removeprefix(BASE_URL).lstrip("/")
                    results.append(
                        SearchResult(
                            source_id=source_id,
                            title=game["title"],
                            platform=game["platform"],
                            url=game["url"],
                        )
                    )
                    if len(results) >= limit:
                        return results

        return results
