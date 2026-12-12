import base64
import sys
import types
import unittest
from dataclasses import dataclass, field
from types import SimpleNamespace


def _ensure_sdk_stub() -> None:
    """Provide a minimal rom_hub_sdk stub when running tests outside ROM Hub."""
    if "rom_hub_sdk" in sys.modules:
        return

    sdk = types.ModuleType("rom_hub_sdk")

    @dataclass
    class SearchResult:
        source_id: str
        title: str
        platform: str
        url: str | None = None

    @dataclass
    class FetchFile:
        url: str
        filename: str
        headers: dict[str, str] = field(default_factory=dict)

    @dataclass
    class FetchPlan:
        platform: str
        files: list[FetchFile]

    class SearchProvider:
        def __init__(self, ctx=None):
            self.ctx = ctx

    class ImportProvider:
        def __init__(self, ctx=None):
            self.ctx = ctx

    sdk.SearchResult = SearchResult
    sdk.FetchFile = FetchFile
    sdk.FetchPlan = FetchPlan
    sdk.SearchProvider = SearchProvider
    sdk.ImportProvider = ImportProvider
    sys.modules["rom_hub_sdk"] = sdk


_ensure_sdk_stub()

from rom_hub_sdk import SearchResult  # noqa: E402
from androidgamehub.importer import Importer, _decode_b64_url, _resolve_platform  # noqa: E402
from androidgamehub.platforms import detect_platform, normalize_console, normalize_platform  # noqa: E402
from androidgamehub.search import Search, _slug_to_title  # noqa: E402


class FakeResponse:
    def __init__(self, status_code: int, text: str):
        self.status_code = status_code
        self.text = text


class FakeHTTP:
    def __init__(self, responses: dict[str, FakeResponse]):
        self.responses = responses

    def get(self, url: str) -> FakeResponse:
        return self.responses.get(url, FakeResponse(404, ""))


class TestAndroidGameHubPlugin(unittest.TestCase):
    def test_platform_normalization(self):
        self.assertEqual(normalize_platform("GameCube"), "ngc")
        self.assertEqual(normalize_platform("ps1"), "psx")
        self.assertEqual(normalize_platform("Sega Dreamcast"), "dc")
        self.assertEqual(normalize_platform("Mega Drive"), "genesis")
        self.assertEqual(normalize_platform("Super Nintendo"), "snes")
        self.assertIsNone(normalize_platform("nonexistent"))
        self.assertIsNone(normalize_console("sites"))
        self.assertEqual(normalize_console("PlayStation 2"), "ps2")

    def test_detect_platform_and_slug_title(self):
        self.assertEqual(detect_platform("mario-kart-double-dash-gcn-rom"), "ngc")
        self.assertEqual(detect_platform("sonic-adventure-dreamcast-iso"), "dc")
        self.assertEqual(detect_platform("super-international-cricket-snes-rom"), "snes")
        self.assertEqual(
            _slug_to_title("mario-kart-double-dash-gcn-rom"),
            "Mario Kart Double Dash",
        )

    def test_decode_b64_url(self):
        raw = "https://downloads.romspedia.com/roms/Mario%20Kart.zip"
        encoded = base64.b64encode(raw.encode("utf-8")).decode("utf-8").rstrip("=")
        self.assertEqual(_decode_b64_url(encoded), raw)
        self.assertIsNone(_decode_b64_url("not-a-valid-url"))

    def test_search_sitemap_dedupes_and_filters(self):
        sitemap_xml = """<?xml version="1.0" encoding="UTF-8"?>
        <urlset>
          <url><loc>https://www.androidgamehub.com/p/roms-nintendo-gamecube-page-1.html</loc></url>
          <url><loc>https://www.androidgamehub.com/p/mario-kart-double-dash-gcn-rom.html</loc></url>
          <url><loc>https://www.androidgamehub.com/p/mario-kart-double-dash-ngc-download.html</loc></url>
          <url><loc>https://www.androidgamehub.com/p/super-mario-64-n64-rom.html</loc></url>
        </urlset>
        """
        ctx = SimpleNamespace(
            http=FakeHTTP(
                {
                    "https://www.androidgamehub.com/sitemap-pages.xml": FakeResponse(
                        200, sitemap_xml
                    )
                }
            )
        )
        provider = Search(ctx)
        results = provider.search("mario", platform="gc", limit=10)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].platform, "ngc")
        self.assertEqual(results[0].title, "Mario Kart Double Dash")

    def test_importer_decodes_gateway_and_resolves_console(self):
        target_url = "https://downloads.romspedia.com/roms/Super%20Smash%20Bros%20Melee.zip"
        encoded = base64.b64encode(target_url.encode("utf-8")).decode("utf-8")
        page_url = "https://www.androidgamehub.com/p/super-smash-bros-melee.html"
        page_html = f"""
        <html>
          <body>
            <span class="label">Console:</span><span class="value">Nintendo GameCube</span>
            <span class="label">File Name:</span><span class="value">Melee.zip</span>
            <a class="dl-btn" href="/p/downloading-your-game.html?url={encoded}">Download</a>
          </body>
        </html>
        """
        ctx = SimpleNamespace(http=FakeHTTP({page_url: FakeResponse(200, page_html)}))
        importer = Importer(ctx)
        plan = importer.plan(
            SearchResult(
                source_id="p/super-smash-bros-melee.html",
                title="Super Smash Bros Melee",
                platform="unknown",
                url=page_url,
            )
        )
        self.assertEqual(plan.platform, "ngc")
        self.assertEqual(len(plan.files), 1)
        self.assertEqual(plan.files[0].url, target_url)
        self.assertEqual(plan.files[0].filename, "Super Smash Bros Melee.zip")
        self.assertEqual(
            plan.files[0].headers, {"Referer": "https://www.androidgamehub.com/"}
        )

    def test_resolve_platform_ignores_invalid_slug_and_uses_page_metadata(self):
        result = SearchResult(
            source_id="p/super-international-cricket.html",
            title="Super International Cricket (Europe)",
            platform="sites",
            url="https://www.androidgamehub.com/p/super-international-cricket.html",
        )
        page_html = '<span class="label">Console:</span><span class="value">Super Nintendo</span>'
        self.assertEqual(_resolve_platform(result, page_html), "snes")

    def test_resolve_platform_raises_when_unknown(self):
        result = SearchResult(
            source_id="p/mystery-game.html",
            title="Mystery Game",
            platform="unknown",
            url="https://www.androidgamehub.com/p/mystery-game.html",
        )
        with self.assertRaisesRegex(RuntimeError, "Could not determine platform"):
            _resolve_platform(result, "<html><body>No console metadata</body></html>")


if __name__ == "__main__":
    unittest.main()
