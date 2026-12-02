"""OEM-layout-backed MK4100 virtual to MK1300 RGB address mapping."""
from __future__ import annotations

import json
import os
import re
from typing import Any

DATA_DIR = os.path.dirname(__file__)
PROFILE_PATH = os.path.join(DATA_DIR, "site_bindings.json")
MK4100_LAYOUT_PATH = os.path.join(DATA_DIR, "oem_mk4100_104m_layout.json")
MK1300_LAYOUT_PATH = os.path.join(DATA_DIR, "oem_mk1300_jyk61_layout.json")


def _read_layout(path: str) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as stream:
        data = json.load(stream)
    if data.get("schema_version") != 1 or not data.get("layout", {}).get("keys"):
        raise ValueError(f"Invalid OEM keyboard layout data: {os.path.basename(path)}")
    return data


_MK4100 = _read_layout(MK4100_LAYOUT_PATH)
_MK1300 = _read_layout(MK1300_LAYOUT_PATH)
_MK4100_KEYS = _MK4100["layout"]["keys"]
_MK1300_KEYS = _MK1300["layout"]["keys"]

SOURCE_SPECIAL_INDEX = {
    "left shift": 84, "right shift": 97,
    "left ctrl": 105, "right ctrl": 118,
    "left alt": 107, "right alt": 115,
    "left win": 106,
}
SOURCE_ALIASES = {
    "=": "+", "backspace": "Back", "scroll": "ScrLock",
    "page up": "PgUp", "page down": "PgDown", "delete": "Delet",
    "num lock": "NumLock", "menu": "App", "comma": "<",
    "period": ">", "slash": "?", "backslash": "\\",
}
TARGET_SPECIAL_INDEX = {
    "left shift": 84, "right shift": 97,
    "left ctrl": 105, "right ctrl": 118,
    "left alt": 107, "right alt": 115,
}
TARGET_ALIASES = {
    "capslock": "Caps", "0)": "0", "-_": "-", "=+": "+",
    "=": "+", "backspace": "Back", "[{": "[", "]}": "]",
    "\\|": "\\", ";:": ";", "\"'": "'", ",<": "<",
    ".>": ">", "/?": "?", "menu": "App", "fn": "Fn",
    "win": "Win", "space": "Space",
}


def _key_by_index(keys: list[dict[str, Any]], index: int) -> dict[str, Any] | None:
    return next((key for key in keys if int(key["index"]) == index), None)


def resolve_source_key_index(virtual_key: str) -> int | None:
    """Get the MK4100 OEM layout index for a source virtual-key label."""
    token = virtual_key.strip()
    special = SOURCE_SPECIAL_INDEX.get(token.casefold())
    if special is not None:
        return special if _key_by_index(_MK4100_KEYS, special) else None
    name = SOURCE_ALIASES.get(token.casefold(), token)
    matches = [key for key in _MK4100_KEYS if str(key["name"]).casefold() == name.casefold()]
    return int(matches[0]["index"]) if len(matches) == 1 else None


def resolve_led_index(physical_key: str) -> tuple[int | None, str]:
    """Resolve a target key label using the MK1300 OEM JYK61 LED layout.

    Site IDs like K42/K56 are deliberately not interpreted as indices.
    """
    token = physical_key.strip()
    if re.fullmatch(r"K\d+", token, flags=re.IGNORECASE):
        return None, f"site ID {token}; target LED address not established"

    special = TARGET_SPECIAL_INDEX.get(token.casefold())
    if special is not None:
        if _key_by_index(_MK1300_KEYS, special):
            return special, "resolved from MK1300 OEM JYK61 layout"
        return None, "side-specific key absent from MK1300 OEM layout"

    name = TARGET_ALIASES.get(token.casefold(), token)
    matches = [key for key in _MK1300_KEYS if str(key["name"]).casefold() == name.casefold()]
    if len(matches) == 1:
        return int(matches[0]["index"]), "resolved from MK1300 OEM JYK61 layout"
    if len(matches) > 1:
        return None, "ambiguous duplicate key side in MK1300 OEM layout"
    return None, "physical label absent from MK1300 OEM JYK61 layout"


def load_site_bindings(path: str = PROFILE_PATH) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Load bindings with independent MK4100 source and MK1300 target indices."""
    with open(path, "r", encoding="utf-8") as stream:
        profile = json.load(stream)
    if profile.get("schema_version") != 1 or profile.get("mapping_kind") != "virtual_to_physical_key":
        raise ValueError("Unsupported site binding profile")

    overrides = profile.get("led_index_overrides", {})
    verified_indices = {
        int(value) for value in overrides.values()
        if isinstance(value, int) or (isinstance(value, str) and value.isdigit())
    }
    rows: list[dict[str, Any]] = []
    for virtual_key, physical_key in profile.get("bindings", {}).items():
        source_index = resolve_source_key_index(str(virtual_key))
        override = overrides.get(str(virtual_key))
        if override is not None:
            led_index = int(override)
            status = "LED address visually tested by user"
            led_verified = True
        else:
            led_index, status = resolve_led_index(str(physical_key))
            if led_index is not None and led_index in verified_indices:
                status = f"OEM index {led_index} conflicts with a visually tested LED address"
                led_index = None
            led_verified = False
        if source_index is None:
            status = f"source key not found in MK4100 OEM layout; {status}"
        rows.append({
            "virtual_key": str(virtual_key),
            "physical_key": str(physical_key),
            "source_key_index": source_index,
            "led_index": led_index,
            "status": status,
            "user_confirmed": True,
            "led_verified": led_verified,
        })
    for virtual_key in profile.get("unmapped_virtual_keys", []):
        rows.append({
            "virtual_key": str(virtual_key),
            "physical_key": "—",
            "source_key_index": resolve_source_key_index(str(virtual_key)),
            "led_index": None,
            "status": "unmapped in supplied site list",
            "user_confirmed": False,
            "led_verified": False,
        })
    return rows, profile
