import html as html_lib
import re
from urllib.parse import urljoin, urlparse

from rom_hub_sdk import SearchProvider, SearchResult

BASE_URL = "https://www.androidgamehub.com"
SITEMAP_PAGES_URL = f"{BASE_URL}/sitemap-pages.xml"

LOC_RE = re.compile(r"<loc>\s*(https?://[^<\s]+)\s*</loc>", re.IGNORECASE)

# Skip non-game pages (hubs, guides, download gateway, legal/info pages)
SKIP_PREFIXES = (
    "roms-",
    "downloading-your-game",
    "download-",
    "free-download-",
    "playstation-2-ps2-roms",
    "playstation-3-ps3-roms",
    "nintendo-3ds-roms",
    "nintendo-wii-roms",
    "game-boy-advance-roms",
    "nd64roms",
    "emulators-hub",
    "emulator-guide",
    "best-games-",
    "gamehub-",
    "winlator-",
    "apps",
    "privacy-policy",
    "about-us",
    "disclaimer",
    "contact-us",
)

PLATFORM_HUBS: dict[str, str] = {
    "psvita": "/p/roms-vita-p1.html",
    "psp": "/p/free-download-psp-roms-android-gamehub.html",
    "psx": "/p/roms-playstation-1-page-1.html",
    "ps2": "/p/playstation-2-ps2-roms-download-1.html",
    "ps3": "/p/playstation-3-ps3-roms-download-1.html",
    "xbox": "/p/roms-xbox-p1.html",
    "switch": "/p/roms-nintendo-switch-p1.html",
    "ngc": "/p/roms-nintendo-gamecube-page-1.html",
    "n64": "/p/nd64roms.html",
    "gba": "/p/game-boy-advance-roms.html",
    "gbc": "/p/roms-gbc-p1.html",
    "3ds": "/p/nintendo-3ds-roms-download-decrypted.html",
    "nds": "/p/roms-nintendo-ds.html",
    "wii": "/p/nintendo-wii-roms-isos-download-free.html",
    "genesis": "/p/roms-sega-genesis-p1.html",
    "mame": "/p/roms-mame.html",
    "dc": "/p/roms-sega-dreamcast-p1.html",
    "zxspectrum": "/p/roms-spectrum-p1.html",
}

PLATFORM_KEYWORDS: dict[str, tuple[str, ...]] = {
    "psvita": ("vita", "psvita"),
    "psp": ("psp", "ppsspp"),
    "psx": ("ps1", "psx", "playstation-1"),
    "ps2": ("ps2", "playstation-2"),
    "ps3": ("ps3", "playstation-3"),
    "xbox": ("xbox",),
    "switch": ("switch", "nsp", "xci"),
    "ngc": ("gcn", "gamecube", "ngc"),
    "n64": ("n64", "nd64"),
    "gba": ("gba", "game-boy-advance"),
    "gbc": ("gbc", "game-boy-color"),
    "3ds": ("3ds",),
    "nds": ("nds", "nintendo-ds"),
    "wii": ("wii",),
    "genesis": ("gen", "genesis", "megadrive"),
    "mame": ("mame", "arcade"),
    "dc": ("dreamcast", "dc"),
    "zxspectrum": ("spectrum",),
}

PLATFORM_ALIASES: dict[str, str] = {
    "vita": "psvita",
    "playstationvita": "psvita",
    "playstationportable": "psp",
    "ppsspp": "psp",
    "ps1": "psx",
    "psx": "psx",
    "psone": "psx",
    "playstation": "psx",
    "playstation1": "psx",
    "playstation2": "ps2",
    "playstation3": "ps3",
    "originalxbox": "xbox",
    "nintendoswitch": "switch",
    "ns": "switch",
    "gc": "ngc",
    "gcn": "ngc",
    "ngc": "ngc",
    "gamecube": "ngc",
    "nintendogamecube": "ngc",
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
    "genesisslashmegadrive": "genesis",
    "arcade": "mame",
    "dc": "dc",
    "dreamcast": "dc",
    "segadreamcast": "dc",
    "spectrum": "zxspectrum",
    "zxs": "zxspectrum",
}

STRIP_SUFFIX_RE = re.compile(
    r"[-_](?:rom|roms|iso|download|free|usa|europe|japan|world|gen|gcn|ngc|psp|ps1|psx|ps2|ps3|wii|nds|3ds|gba|gbc|n64|vita|switch|xbox|mame|dc)(?:[-_]\d+)?$",
    re.IGNORECASE,
)

# Hub-page fallback regexes (used if sitemap is unavailable or empty)
GD_BLOCK_RE = re.compile(r"(?:const|let|var)\s+gD\s*=\s*\{(.*?)\};", re.DOTALL)
GD_ENTRY_RE = re.compile(r'["\'][^"\']+["\']\s*:\s*\{([^}]+)\}')
TITLE_RE = re.compile(r'title\s*:\s*["\']([^"\']+)["\']')
POST_URL_RE = re.compile(r'postUrl\s*:\s*["\']([^"\']+)["\']')


def _normalize_platform(platform: str | None) -> str | None:
    if not platform:
        return None
    key = re.sub(r"[\s_\-]+", "", platform.strip().lower())
    key = PLATFORM_ALIASES.get(key, key)
    return key if key in PLATFORM_KEYWORDS else None


def _detect_platform(slug: str) -> str:
    tokens = set(re.split(r"[-_]+", slug.lower()))
    for plat, kws in PLATFORM_KEYWORDS.items():
        if any(kw in tokens for kw in kws):
            return plat
    return "unknown"


def _slug_to_title(slug: str) -> str:
    clean = re.sub(r"_\d+$", "", slug)
    for _ in range(4):
        new_clean = STRIP_SUFFIX_RE.sub("", clean)
        if new_clean == clean:
            break
        clean = new_clean
    return clean.replace("-", " ").replace("_", " ").strip().title() or slug


def _dedupe_key(title: str, platform: str) -> tuple[str, str]:
    norm_title = re.sub(r"[^a-z0-9]+", "", title.lower())
    return (norm_title, platform.lower())


def _extract_locs(xml_text: str) -> list[str]:
    return [html_lib.unescape(m.group(1).strip()) for m in LOC_RE.finditer(xml_text)]


class Search(SearchProvider):
    def _iter_sitemap_page_urls(self) -> list[str]:
        """Fetch Blogger's sitemap-pages.xml, following sitemap-index child pages if present."""
        resp = self.ctx.http.get(SITEMAP_PAGES_URL)
        if resp.status_code != 200 or not resp.text:
            return []

        text = resp.text
        locs = _extract_locs(text)
        if not locs:
            return []

        # Blogger splits sitemaps >500 URLs into a <sitemapindex> pointing to ?page=1, ?page=2, ...
        if "<sitemapindex" in text.lower() or any("sitemap-pages.xml" in u for u in locs):
            page_urls: list[str] = []
            for child_url in locs:
                child_resp = self.ctx.http.get(child_url)
                if child_resp.status_code == 200 and child_resp.text:
                    page_urls.extend(_extract_locs(child_resp.text))
            return page_urls

        return locs

    def _search_hub_fallback(
        self,
        query_words: list[str],
        target_platform: str | None,
        limit: int,
    ) -> list[SearchResult]:
        hubs = (
            [(target_platform, PLATFORM_HUBS[target_platform])]
            if target_platform and target_platform in PLATFORM_HUBS
            else list(PLATFORM_HUBS.items())
        )
        results: list[SearchResult] = []
        seen_paths: set[str] = set()
        seen_games: set[tuple[str, str]] = set()

        for plat_slug, hub_path in hubs:
            resp = self.ctx.http.get(urljoin(BASE_URL, hub_path))
            if resp.status_code != 200 or not resp.text:
                continue
            gd_match = GD_BLOCK_RE.search(resp.text)
            if not gd_match:
                continue
            for entry_match in GD_ENTRY_RE.finditer(gd_match.group(1)):
                body = entry_match.group(1)
                title_m = TITLE_RE.search(body)
                url_m = POST_URL_RE.search(body)
                if not title_m or not url_m:
                    continue
                title = html_lib.unescape(title_m.group(1))
                if query_words and not all(w in title.lower() for w in query_words):
                    continue
                url = urljoin(BASE_URL, html_lib.unescape(url_m.group(1)))
                path = urlparse(url).path.lstrip("/")
                key = _dedupe_key(title, plat_slug)
                if path.lower() in seen_paths or key in seen_games:
                    continue
                seen_paths.add(path.lower())
                seen_games.add(key)
                results.append(
                    SearchResult(
                        source_id=path,
                        title=title,
                        platform=plat_slug,
                        url=f"{BASE_URL}/{path}",
                    )
                )
                if len(results) >= limit:
                    return results
        return results

    def search(
        self,
        query: str,
        platform: str | None,
        limit: int,
    ) -> list[SearchResult]:
        query_words = [w for w in re.split(r"[\s\-_]+", query.strip().lower()) if w]
        target_platform = _normalize_platform(platform)
        if platform and not target_platform:
            return []

        results: list[SearchResult] = []
        seen_paths: set[str] = set()
        seen_games: set[tuple[str, str]] = set()

        sitemap_urls = self._iter_sitemap_page_urls()
        for url in sitemap_urls:
            path = urlparse(url).path.lstrip("/")
            path_lower = path.lower()
            if not path_lower.startswith("p/") or not path_lower.endswith(".html"):
                continue

            slug = path[2:-5]
            slug_lower = slug.lower()
            if slug_lower.startswith(SKIP_PREFIXES):
                continue

            if query_words and not all(w in slug_lower for w in query_words):
                continue

            detected_plat = _detect_platform(slug_lower)
            if target_platform and detected_plat != target_platform:
                continue

            title = _slug_to_title(slug)
            game_key = _dedupe_key(title, detected_plat)
            if path_lower in seen_paths or game_key in seen_games:
                continue

            seen_paths.add(path_lower)
            seen_games.add(game_key)

            results.append(
                SearchResult(
                    source_id=path,
                    title=title,
                    platform=detected_plat,
                    url=f"{BASE_URL}/{path}",
                )
            )
            if len(results) >= limit:
                return results

        if not results and not sitemap_urls:
            return self._search_hub_fallback(query_words, target_platform, limit)

        return results
