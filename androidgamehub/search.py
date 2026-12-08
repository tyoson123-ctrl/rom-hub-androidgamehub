import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from rom_hub_sdk import SearchProvider, SearchResult

BASE_URL = "https://www.androidgamehub.com"

# Console hub entry pages extracted from the site's "ROMs Hub" navigation menu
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
    "psx": "ps1",
    "playstation": "ps1",
    "gc": "gamecube",
    "gcn": "gamecube",
    "ngc": "gamecube",
    "ds": "nds",
    "megadrive": "genesis",
    "md": "genesis",
    "sega-genesis": "genesis",
    "arcade": "mame",
    "dc": "dreamcast",
    "spectrum": "zxspectrum",
}

# Matches each game object inside `const gD = { "key": { ... } };`
GD_BLOCK_RE = re.compile(r"const\s+gD\s*=\s*\{(.*?)\n\};", re.DOTALL)
GD_ENTRY_RE = re.compile(r'"[^"]+"\s*:\s*\{([^}]+)\}')
FIELD_RE = {
    "title": re.compile(r'title\s*:\s*"([^"]+)"'),
    "postUrl": re.compile(r'postUrl\s*:\s*"([^"]+)"'),
    "filename": re.compile(r'filename\s*:\s*"([^"]+)"'),
    "size": re.compile(r'size\s*:\s*"([^"]+)"'),
    "region": re.compile(r'region\s*:\s*"([^"]+)"'),
}


def _normalize_platform(platform: str | None) -> str | None:
    if not platform:
        return None
    key = platform.strip().lower().replace(" ", "")
    key = PLATFORM_ALIASES.get(key, key)
    return key if key in PLATFORM_HUBS else None


def _extract_games_from_html(html: str, platform_slug: str) -> list[dict]:
    games: list[dict] = []

    # Primary: parse inline JS `const gD = { ... };` (works without JS execution)
    gd_match = GD_BLOCK_RE.search(html)
    if gd_match:
        for entry_match in GD_ENTRY_RE.finditer(gd_match.group(1)):
            body = entry_match.group(1)
            title_m = FIELD_RE["title"].search(body)
            url_m = FIELD_RE["postUrl"].search(body)
            if not title_m or not url_m:
                continue

            games.append(
                {
                    "title": title_m.group(1),
                    "url": urljoin(BASE_URL, url_m.group(1)),
                    "platform": platform_slug,
                }
            )
        if games:
            return games

    # Fallback: parse static `.rom-card` elements if a hub page renders HTML directly
    soup = BeautifulSoup(html, "html.parser")
    for card in soup.select("a.rom-card[href]"):
        title = card.get("data-name") or (
            card.select_one(".rom-title").get_text(strip=True)
            if card.select_one(".rom-title")
            else ""
        )
        if not title:
            continue
        games.append(
            {
                "title": title,
                "url": urljoin(BASE_URL, card["href"]),
                "platform": platform_slug,
            }
        )
    return games


def _extract_pagination_urls(html: str, current_url: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    urls: list[str] = []
    for a in soup.select("#pagination a.page-num[href]"):
        href = urljoin(BASE_URL, a["href"])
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
        query_lower = query.strip().lower()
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

        for plat_slug, hub_path in hubs_to_scan:
            first_url = urljoin(BASE_URL, hub_path)
            resp = self.ctx.http.get(first_url)
            if resp.status_code != 200:
                continue

            pages_to_parse = [resp.text]

            # Follow pagination when a specific platform is selected
            if target_platform:
                for page_url in _extract_pagination_urls(resp.text, first_url):
                    if len(results) >= limit:
                        break
                    page_resp = self.ctx.http.get(page_url)
                    if page_resp.status_code == 200:
                        pages_to_parse.append(page_resp.text)

            for html in pages_to_parse:
                for game in _extract_games_from_html(html, plat_slug):
                    if query_lower and query_lower not in game["title"].lower():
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
