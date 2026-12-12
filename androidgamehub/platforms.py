"""Shared platform definitions and normalization helpers for Android GameHub."""

import re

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
    "snes": "/p/roms-super-nintendo-snes-p1.html",
    "nes": "/p/roms-nes-p1.html",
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
    "snes": ("snes", "super-nintendo", "sfc", "super-famicom"),
    "nes": ("nes", "famicom"),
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
    "psvita": "psvita",
    "vita": "psvita",
    "playstationvita": "psvita",
    "psp": "psp",
    "playstationportable": "psp",
    "ppsspp": "psp",
    "ps1": "psx",
    "psx": "psx",
    "psone": "psx",
    "playstation": "psx",
    "playstation1": "psx",
    "ps2": "ps2",
    "playstation2": "ps2",
    "ps3": "ps3",
    "playstation3": "ps3",
    "xbox": "xbox",
    "originalxbox": "xbox",
    "switch": "switch",
    "nintendoswitch": "switch",
    "ns": "switch",
    "gc": "ngc",
    "gcn": "ngc",
    "ngc": "ngc",
    "gamecube": "ngc",
    "nintendogamecube": "ngc",
    "n64": "n64",
    "nintendo64": "n64",
    "snes": "snes",
    "sfc": "snes",
    "supernintendo": "snes",
    "supernintendoentertainmentsystem": "snes",
    "superfamicom": "snes",
    "nes": "nes",
    "famicom": "nes",
    "nintendoentertainmentsystem": "nes",
    "gba": "gba",
    "gameboyadvance": "gba",
    "gbc": "gbc",
    "gameboycolor": "gbc",
    "3ds": "3ds",
    "nintendo3ds": "3ds",
    "ds": "nds",
    "nds": "nds",
    "nintendods": "nds",
    "wii": "wii",
    "nintendowii": "wii",
    "megadrive": "genesis",
    "md": "genesis",
    "segagenesis": "genesis",
    "segamegadrive": "genesis",
    "genesis": "genesis",
    "genesisslashmegadrive": "genesis",
    "mame": "mame",
    "arcade": "mame",
    "dc": "dc",
    "dreamcast": "dc",
    "segadreamcast": "dc",
    "zxspectrum": "zxspectrum",
    "spectrum": "zxspectrum",
    "zxs": "zxspectrum",
}


def normalize_platform(platform: str | None) -> str | None:
    """Normalize a platform string to a supported canonical RomM slug, or None."""
    if not platform:
        return None
    key = re.sub(r"[\s_\-]+", "", platform.strip().lower())
    key = PLATFORM_ALIASES.get(key, key)
    return key if key in PLATFORM_KEYWORDS else None


def normalize_console(value: str | None) -> str | None:
    """Normalize a console label to a valid canonical RomM slug, or None if unrecognized."""
    return normalize_platform(value)


def detect_platform(slug: str) -> str:
    """Infer a canonical platform slug from a URL slug."""
    tokens = set(re.split(r"[-_]+", slug.lower()))
    for plat, kws in PLATFORM_KEYWORDS.items():
        if any(kw in tokens for kw in kws):
            return plat
    return "unknown"
