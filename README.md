# rom-hub-androidgamehub

A [ROM Hub](https://github.com/BlizzHacker/rom-hub) (RPP v1) search and import plugin for `androidgamehub.com`.

> **Unofficial plugin:** Not affiliated with or endorsed by ROM Hub, ROMarr, RomM, Gaseous, Retrom, or Android GameHub.

## Capabilities

| Capability | Source / Endpoint | Behavior |
| :--- | :--- | :--- |
| **Search** | `/sitemap-pages.xml` (with platform hub fallback) | Indexes game pages from the Blogger sitemap, filters non-game pages, normalizes platform slugs, and deduplicates results. |
| **Importer** | Game page HTML | Extracts direct archive links or decodes Base64 gateway download URLs and returns a `FetchPlan` with the required `Referer` header. |

## Supported Platforms

`psvita`, `psp`, `psx`, `ps2`, `ps3`, `xbox`, `switch`, `ngc`, `n64`, `snes`, `nes`, `gba`, `gbc`, `3ds`, `nds`, `wii`, `genesis`, `mame`, `dc`, `zxspectrum`

Platform slugs are normalized to align with RomM folder conventions (e.g., `ps1` -> `psx`, `gc`/`gcn` -> `ngc`, `dreamcast` -> `dc`, `super-nintendo` -> `snes`).

## Installation

Install directly from a pinned release tag using the ROM Hub CLI:

```bash
rom-hub plugin install https://github.com/tyoson123-ctrl/rom-hub-androidgamehub --ref v0.2.3
```

No API key or configuration is required.

## Usage

```bash
# Search across all platforms
rom-hub search androidgamehub "zelda"

# Search filtered by platform
rom-hub search androidgamehub "mario" --platform ngc

# Import a result using its source_id
rom-hub import androidgamehub "p/example-game-page.html"
```

## Network Permissions

ROM Hub enforces a default-deny network allowlist declared in `manifest.toml`. This plugin requests access only to:

* `www.androidgamehub.com` / `androidgamehub.com` — sitemap, hub pages, and game pages
* `downloads.romspedia.com`, `dl.romsretro.com`, `dlq.romsretro.com`, `archive.org` — upstream file mirrors linked from game pages

*Note: If an upstream game page redirects to a mirror host not listed above, the ROM Hub broker will block the download. Please open an issue with the game title so the host can be reviewed.*

## Development & Testing

```bash
# Works with either built-in unittest or pytest
python -m unittest discover -v -s tests
# or:
pip install -e ".[dev]"
pytest
```

## Source & License

* **Plugin code:** Licensed under the [MIT License](LICENSE). This repository bundles no game files or copyrighted assets.
* **Upstream source:** `androidgamehub.com` is a third-party ROM index hosting commercial and retro game archives. Users are responsible for ensuring they have the legal right to download and use any files retrieved through this plugin.
