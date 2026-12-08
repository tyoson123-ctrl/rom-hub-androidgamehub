import re
from urllib.parse import urlparse

from rom_hub_sdk import SearchProvider, SearchResult

BASE_URL = "https://www.androidgamehub.com"
SITEMAP_URL = f"{BASE_URL}/sitemap-pages.xml"

LOC_RE = re.compile(r"<loc>(https?://[^<]+)</loc>", re.IGNORECASE)

# Skip non-game pages (hubs, guides, download gateway, policies)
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

PLATFORM_KEYWORDS: dict[str, tuple[str, ...]] = {
    "psvita": ("vita", "psvita"),
    "psp": ("psp", "ppsspp"),
    "ps1": ("ps1", "psx", "playstation-1"),
    "ps2": ("ps2", "playstation-2"),
    "ps3": ("ps3", "playstation-3"),
    "xbox": ("xbox",),
    "switch": ("switch", "nsp", "xci"),
    "gamecube": ("gcn", "gamecube", "ngc"),
    "n64": ("n64", "nd64"),
    "gba": ("gba", "game-boy-advance"),
    "gbc": ("gbc", "game-boy-color"),
    "3ds": ("3ds",),
    "nds": ("nds", "nintendo-ds"),
    "wii": ("wii",),
    "genesis": ("gen", "genesis", "megadrive"),
    "mame": ("mame", "arcade"),
    "dreamcast": ("dreamcast", "dc"),
    "zxspectrum": ("spectrum",),
}

PLATFORM_ALIASES: dict[str, str] = {
    "vita": "psvita",
    "playstationvita": "psvita",
    "playstationportable": "psp",
    "psx": "ps1",
    "psone": "ps1",
    "playstation": "ps1",
    "playstation1": "ps1",
    "playstation2": "ps2",
    "playstation3": "ps3",
    "nintendoswitch": "switch",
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
    "arcade": "mame",
    "dc": "dreamcast",
    "segadreamcast": "dreamcast",
    "spectrum": "zxspectrum",
}

STRIP_SUFFIX_RE = re.compile(
    r"[-_](?:rom|roms|iso|download|free|usa|europe|japan|world|gen|gcn|psp|ps1|ps2|ps3|wii|nds|3ds|gba|gbc|n64|vita|switch|xbox|mame|dc)(?:[-_]\d+)?$",
    re.IGNORECASE,
)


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


class Search(SearchProvider):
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

        resp = self.ctx.http.get(SITEMAP_URL)
        if resp.status_code != 200:
            raise RuntimeError(f"Failed to fetch sitemap (HTTP {resp.status_code})")


        results: list[SearchResult] = []
        seen: set[str] = set()

        for match in LOC_RE.finditer(resp.text):
            url = match.group(1).strip()
            path = urlparse(url).path.lstrip("/")
            if not path.startswith("p/") or not path.endswith(".html"):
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

            if url in seen:
                continue
            seen.add(url)

            results.append(
                SearchResult(
                    source_id=path,
                    title=_slug_to_title(slug),
                    platform=detected_plat,
                    url=url,
                )
            )
            if len(results) >= limit:
                break

        return results
