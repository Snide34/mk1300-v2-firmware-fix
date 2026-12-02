"""
Brand-inspired static lighting patterns for MK1300 V2 60% keyboard.

Colour schemes inspired by the signature looks of big keyboard brands
(Razer, Corsair, Logitech G, SteelSeries, HyperX, Ducky, Keychron,
Alienware, Glorious). These are original static interpretations, not
copies of any proprietary lighting engine.

Part of the mk1300v2 project (Apache-2.0).
"""

import math
from typing import Dict, List
from .layout import KEYBOARD_LAYOUT, Key
from .effects import RGBColor, Pattern, hsl, js_round, nx, ny, row, zone


def _is_wasd(k: Key) -> bool:
    return k.name in ("W", "A", "S", "D")


def _is_qwer(k: Key) -> bool:
    return k.name in ("Q", "W", "E", "R")


def _is_arrows_keys(k: Key) -> bool:
    return k.name in ("Esc", "Enter", "Space")


# ── Brand signature looks ────────────────────────────────────────────────────

def razerGreen(keys: List[Key]) -> List[RGBColor]:
    """Razer signature green with glowing WASD cluster."""
    res = []
    for k in keys:
        if _is_wasd(k):
            res.append(hsl(180, 1, 0.75))          # bright cyan-white WASD
        elif k.name == "Esc":
            res.append(hsl(0, 1, 0.55))            # red Esc accent
        else:
            res.append(hsl(108, 1, 0.30))          # Razer green base
    return res


def chromaWaveStatic(keys: List[Key]) -> List[RGBColor]:
    """Frozen Razer Chroma rainbow wave across the rows."""
    res = []
    for k in keys:
        hue = (nx(k) * 300 + ny(k) * 40) % 360
        res.append(hsl(hue, 1, 0.50))
    return res


def logiPlayful(keys: List[Key]) -> List[RGBColor]:
    """Logitech G-style playful blue-to-purple row gradient."""
    hues = [215, 235, 260, 285, 320]
    res = []
    for k in keys:
        r = row(k) if 0 <= row(k) < len(hues) else 0
        if _is_wasd(k):
            res.append(hsl(190, 1, 0.65))
        else:
            res.append(hsl(hues[r], 1, 0.46))
    return res


def corsairYellow(keys: List[Key]) -> List[RGBColor]:
    """Corsair racing-yellow with dark grey modifier frame."""
    res = []
    for k in keys:
        if zone(k) == "mod":
            res.append(hsl(220, 0.10, 0.10))       # near-black grey frame
        elif k.name == "Esc":
            res.append(hsl(0, 1, 0.50))
        else:
            res.append(hsl(48, 1, 0.50))           # corsair yellow
    return res


def steelSeries(keys: List[Key]) -> List[RGBColor]:
    """SteelSeries-style orange columns with white QWER glow."""
    res = []
    for k in keys:
        if _is_qwer(k):
            res.append(hsl(0, 0, 0.92))            # white QWER
        elif k.name == "Esc":
            res.append(hsl(30, 1, 0.60))
        else:
            # vertical gradient dark red -> bright orange
            res.append(hsl(20, 1, 0.12 + nx(k) * 0.36))
    return res


def hyperxRed(keys: List[Key]) -> List[RGBColor]:
    """HyperX alloy red on gunmetal."""
    res = []
    for k in keys:
        if zone(k) == "mod":
            res.append(hsl(210, 0.08, 0.08))
        elif _is_wasd(k):
            res.append(hsl(0, 1, 0.60))            # brighter WASD red
        else:
            res.append(hsl(0, 0.85, 0.34))
    return res


def duckyWhite(keys: List[Key]) -> List[RGBColor]:
    """Ducky One clean white with pastel number-row accent."""
    res = []
    for k in keys:
        if zone(k) == "num":
            res.append(hsl(325, 0.85, 0.70))       # pastel pink number row
        elif k.name == "Esc":
            res.append(hsl(325, 0.90, 0.55))
        else:
            res.append(hsl(0, 0, 0.88))            # clean white
    return res


def keychronRetro(keys: List[Key]) -> List[RGBColor]:
    """Keychron retro beige/orange warm look."""
    res = []
    for k in keys:
        if zone(k) == "mod":
            res.append(hsl(35, 0.65, 0.42))        # warm beige modifiers
        elif zone(k) == "num":
            res.append(hsl(18, 0.90, 0.52))        # burnt orange number row
        else:
            res.append(hsl(45, 0.55, 0.62))        # creamy alphas
    return res


def alienwareCyan(keys: List[Key]) -> List[RGBColor]:
    """Alienware alien-cyan on deep space black."""
    res = []
    for k in keys:
        if zone(k) == "mod":
            res.append(hsl(200, 1, 0.10))          # faint cyan mods
        elif k.name == "Esc":
            res.append(hsl(160, 1, 0.60))
        else:
            res.append(hsl(185, 1, 0.42))          # alien cyan
    return res


def gloriousBlackout(keys: List[Key]) -> List[RGBColor]:
    """Glorious stealth blackout — near-black with violet glow edges."""
    res = []
    for k in keys:
        edge = nx(k) < 0.08 or nx(k) > 0.92 or ny(k) < 0.1 or ny(k) > 0.9
        if edge:
            res.append(hsl(270, 0.85, 0.28))       # violet edge glow
        else:
            res.append(hsl(270, 0.60, 0.045))      # deep black core
    return res


def gamingZones(keys: List[Key]) -> List[RGBColor]:
    """Classic esports zone lighting: each block gets its brand colour."""
    res = []
    for k in keys:
        r = row(k)
        zone_hue = {0: 185, 1: 300, 2: 0, 3: 120, 4: 45}.get(r, 200)
        if _is_wasd(k):
            res.append(hsl(0, 1, 0.62))            # red WASD
        elif zone(k) == "mod":
            res.append(hsl(220, 0.30, 0.10))
        else:
            res.append(hsl(zone_hue, 1, 0.50))
    return res


def tokyoNights(keys: List[Key]) -> List[RGBColor]:
    """Tokyo Night signature — indigo/purple/cyan neon city."""
    res = []
    for k in keys:
        hue = 215 + ny(k) * 60 - nx(k) * 25
        if k.name == "Esc":
            res.append(hsl(340, 1, 0.55))
        elif _is_wasd(k):
            res.append(hsl(190, 1, 0.62))
        else:
            res.append(hsl(hue, 0.85, 0.42))
    return res


BRAND_PATTERNS: List[Pattern] = [
    Pattern(id="razergreen", name="Razer Green", icon="🐍", fn=razerGreen),
    Pattern(id="chromawave", name="Chroma Wave", icon="🌈", fn=chromaWaveStatic),
    Pattern(id="logiplayful", name="Logi Playful", icon="🔵", fn=logiPlayful),
    Pattern(id="corsairyellow", name="Corsair Racing", icon="🟡", fn=corsairYellow),
    Pattern(id="steelseries", name="SteelSeries Orange", icon="🟠", fn=steelSeries),
    Pattern(id="hyperxred", name="HyperX Red", icon="🔴", fn=hyperxRed),
    Pattern(id="duckywhite", name="Ducky White", icon="🦆", fn=duckyWhite),
    Pattern(id="keychronretro", name="Keychron Retro", icon="📼", fn=keychronRetro),
    Pattern(id="alienwarecyan", name="Alienware Cyan", icon="👽", fn=alienwareCyan),
    Pattern(id="blackout", name="Glorious Blackout", icon="🖤", fn=gloriousBlackout),
    Pattern(id="gamingzones", name="Esports Zones", icon="🎮", fn=gamingZones),
    Pattern(id="tokyonights", name="Tokyo Nights", icon="🌃", fn=tokyoNights),
]

BRAND_PATTERNS_BY_ID: Dict[str, Pattern] = {p.id: p for p in BRAND_PATTERNS}


# ── Brand logo painters (per-key approximations of each brand's mark) ────────

def _logo_keys(keys):
    for k in keys:
        cx = k.x + k.w / 2.0
        cy = k.y + 0.5
        yield k, cx, cy


def razerLogo(keys):
    """Triple-snake V in Razer green on black."""
    res = []
    for k, cx, cy in _logo_keys(keys):
        d = abs(cx - 6.75)
        if k.y <= 3.5 and abs(d - (k.y * 2.0 + 0.6)) < 0.85:
            res.append(hsl(108, 1, 0.42))           # Razer green V
        else:
            res.append(hsl(150, 1, 0.05))
    return res


def corsairLogo(keys):
    """Yellow racing sail on black."""
    res = []
    for k, cx, cy in _logo_keys(keys):
        if cx >= 4.2 and cx <= 9.6 and cy <= (9.6 - cx) * (4.0 / 5.4) + 0.3:
            res.append(hsl(52, 1, 0.50))            # Corsair yellow sail
        else:
            res.append(hsl(220, 0.15, 0.05))
    return res


def logiLogo(keys):
    """Logitech-style blue ring."""
    res = []
    for k, cx, cy in _logo_keys(keys):
        e = (((cx - 6.75) / 2.7) ** 2 + ((cy - 2.0) / 1.8) ** 2) ** 0.5
        if 0.75 <= e <= 1.30:
            res.append(hsl(202, 1, 0.50))           # blue ring
        else:
            res.append(hsl(225, 1, 0.06))
    return res


def hyperxLogo(keys):
    """HyperX red diagonal bands on gunmetal."""
    res = []
    for k, cx, cy in _logo_keys(keys):
        v = cx * 1.1 - cy * 1.9
        if v % 5.2 < 2.0:
            res.append(hsl(0, 0.95, 0.42))
        else:
            res.append(hsl(210, 0.12, 0.07))
    return res


def steelSeriesLogo(keys):
    """SteelSeries orange double diagonal on black."""
    res = []
    for k, cx, cy in _logo_keys(keys):
        v = cx + cy * 2.2
        if v % 6.0 < 1.4:
            res.append(hsl(22, 1, 0.50))
        else:
            res.append(hsl(0, 0, 0.05))
    return res


def duckyLogo(keys):
    """Little yellow duck on white."""
    res = []
    for k, cx, cy in _logo_keys(keys):
        head = (((cx - 5.2) / 1.5) ** 2 + ((cy - 1.6) / 1.3) ** 2) ** 0.5
        if abs(cx - 4.7) < 0.6 and abs(cy - 1.2) < 0.5:
            res.append(hsl(0, 0, 0.03))             # eye
        elif 6.4 <= cx <= 7.3 and 1.3 <= cy <= 1.9:
            res.append(hsl(28, 1, 0.50))            # beak
        elif head < 1.0:
            res.append(hsl(46, 1, 0.55))            # duck head
        else:
            res.append(hsl(0, 0, 0.85))             # white base
    return res


def keychronLogo(keys):
    """Orange K letter on black."""
    res = []
    for k, cx, cy in _logo_keys(keys):
        bar = 4.5 <= cx <= 5.7
        diag_up = cx > 5.7 and cy < 2.0 and abs((cx - 5.7) - (2.0 - cy) * 1.5) < 0.9
        diag_dn = cx > 5.7 and cy >= 2.0 and abs((cx - 5.7) - (cy - 2.0) * 1.5) < 0.9
        if bar or diag_up or diag_dn:
            res.append(hsl(28, 1, 0.50))            # orange K
        else:
            res.append(hsl(35, 0.4, 0.06))
    return res


def alienwareLogo(keys):
    """Alien head: cyan outline with glowing eyes."""
    res = []
    for k, cx, cy in _logo_keys(keys):
        e = (((cx - 6.75) / 3.1) ** 2 + ((cy - 2.0) / 2.1) ** 2) ** 0.5
        if abs(cx - 5.4) < 0.7 and abs(cy - 1.5) < 0.5:
            res.append(hsl(140, 1, 0.60))           # left eye
        elif abs(cx - 8.1) < 0.7 and abs(cy - 1.5) < 0.5:
            res.append(hsl(140, 1, 0.60))           # right eye
        elif 0.80 <= e <= 1.25:
            res.append(hsl(185, 1, 0.50))           # cyan head outline
        else:
            res.append(hsl(200, 1, 0.03))
    return res


def gloriousLogo(keys):
    """White G ring on near-black."""
    res = []
    for k, cx, cy in _logo_keys(keys):
        e = (((cx - 6.75) / 2.6) ** 2 + ((cy - 2.0) / 1.8) ** 2) ** 0.5
        if 6.9 <= cx <= 8.0 and 1.7 <= cy <= 2.7:
            res.append(hsl(0, 0, 0.90))             # G crossbar
        elif 0.80 <= e <= 1.25 and not (cx > 6.9 and cy < 2.0):
            res.append(hsl(0, 0, 0.90))             # open ring
        else:
            res.append(hsl(270, 0.6, 0.05))
    return res


# GUI brand-swatch name -> logo painter
BRAND_LOGOS = {
    "Razer": razerLogo,
    "Corsair": corsairLogo,
    "Logitech": logiLogo,
    "HyperX": hyperxLogo,
    "SteelSeries": steelSeriesLogo,
    "Ducky": duckyLogo,
    "Keychron": keychronLogo,
    "Alienware": alienwareLogo,
}
