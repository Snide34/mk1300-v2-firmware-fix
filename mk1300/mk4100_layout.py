"""Full-size reference geometry copied from the OEM JYK200 104M profile."""
from __future__ import annotations

import json
import os

_PROFILE_PATH = os.path.join(os.path.dirname(__file__), "oem_mk4100_104m_layout.json")
with open(_PROFILE_PATH, "r", encoding="utf-8") as _stream:
    _PROFILE = json.load(_stream)

MK4100_LAYOUT_WIDTH = float(_PROFILE["layout"]["width"])
MK4100_LAYOUT_HEIGHT = float(_PROFILE["layout"]["height"])

# Translate OEM legends to the source virtual-key labels in the user's mapping.
_SITE_IDS_BY_INDEX = {
    14: "Scroll", 21: "~", 33: "=", 34: "Backspace",
    37: "Page Up", 38: "Num Lock", 42: "Tab", 55: "Backslash",
    56: "Delete", 58: "Page Down", 63: "Caps", 84: "Left Shift",
    97: "Right Shift", 105: "Left Ctrl", 106: "Left Win",
    107: "Left Alt", 115: "Right Alt", 116: "Fn", 117: "Menu",
    118: "Right Ctrl", 119: "Left", 120: "Down", 121: "Right",
    123: "Num 0", 124: "Num .",
}
_DISPLAY_BY_INDEX = {
    14: "Scroll", 33: "=", 34: "Bksp", 37: "PgUp", 38: "Num\nLock",
    56: "Del", 58: "PgDn", 62: "Num +", 99: "↑", 104: "Num\nEnter",
    119: "←", 120: "↓", 121: "→", 123: "Num 0", 124: "Num .",
}

MK4100_REFERENCE_LAYOUT = []
for _key in _PROFILE["layout"]["keys"]:
    _index = int(_key["index"])
    _name = str(_key["name"])
    _source_id = _SITE_IDS_BY_INDEX.get(_index, _name)
    if _index == 13:
        _source_id = "Print"
    elif _index == 15:
        _source_id = "Pause"
    elif _index == 33:
        _source_id = "="
    elif _index == 93:
        _source_id = "Comma"
    elif _index == 94:
        _source_id = "Period"
    elif _index == 95:
        _source_id = "Slash"
    elif _index == 84:
        _source_id = "Left Shift"
    elif _index == 97:
        _source_id = "Right Shift"
    elif _index == 105:
        _source_id = "Left Ctrl"
    elif _index == 106:
        _source_id = "Left Win"
    elif _index == 107:
        _source_id = "Left Alt"
    elif _index == 115:
        _source_id = "Right Alt"
    elif _index == 117:
        _source_id = "Menu"
    elif _index == 118:
        _source_id = "Right Ctrl"
    _label = _DISPLAY_BY_INDEX.get(_index, _name)
    MK4100_REFERENCE_LAYOUT.append((
        _source_id, _label, float(_key["x"]), float(_key["y"]),
        float(_key["w"]), float(_key["h"]), _index,
    ))

MK4100_REFERENCE_LAYOUT = tuple(MK4100_REFERENCE_LAYOUT)
