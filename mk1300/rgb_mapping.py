"""User-confirmed physical key to RGB LED mapping profiles.

This module never changes keyboard input/keymap data. Profiles are local JSON.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

PROFILE_VERSION = 1
MAX_LED_INDEX = 125  # protocol reference uses a 126-slot matrix


def load_default_direct_profile() -> tuple[list[dict], str]:
    """Load the bundled, user-supplied MK1300 LED-to-physical-key bindings."""
    path = Path(__file__).with_name("default_led_mapping.json")
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    if payload.get("schema_version") != PROFILE_VERSION or payload.get("mapping_kind") != "led_index_to_physical_key":
        raise ValueError("Bundled default RGB mapping profile has an unsupported format")
    rows = []
    for item in payload.get("entries", []):
        led = item.get("led_index")
        physical = str(item.get("physical_key", ""))
        if type(led) is not int or not 0 <= led <= MAX_LED_INDEX or not physical:
            raise ValueError(f"Invalid bundled RGB mapping entry: {item!r}")
        rows.append({"led_index": led, "physical_key": physical, "verified": bool(item.get("verified", False))})
    return rows, str(payload.get("serial_number", "") or "")


@dataclass
class MappingEntry:
    virtual_key: str
    physical_key: str
    led_index: int
    verified: bool = False


def default_profile(keys: Iterable[tuple[str, int]]) -> list[MappingEntry]:
    """Return a starting hypothesis; no default association is verified."""
    return [MappingEntry(name, name, index, False) for name, index in keys]


def validate(entries: list[MappingEntry]) -> list[str]:
    errors: list[str] = []
    virtuals: set[str] = set()
    physicals: set[str] = set()
    leds: set[int] = set()
    for i, entry in enumerate(entries, 1):
        if not entry.virtual_key.strip():
            errors.append(f"Row {i}: virtual_key is empty")
        elif entry.verified and entry.virtual_key in virtuals:
            errors.append(f"Row {i}: duplicate virtual_key {entry.virtual_key}")
        if entry.verified: virtuals.add(entry.virtual_key)
        if not entry.physical_key.strip():
            errors.append(f"Row {i}: physical_key is empty")
        elif entry.verified and entry.physical_key in physicals:
            errors.append(f"Row {i}: duplicate physical_key {entry.physical_key}")
        if entry.verified: physicals.add(entry.physical_key)
        if not isinstance(entry.led_index, int) or not 0 <= entry.led_index <= MAX_LED_INDEX:
            errors.append(f"Row {i}: led_index must be 0..{MAX_LED_INDEX}")
        elif entry.verified and entry.led_index in leds:
            errors.append(f"Row {i}: duplicate led_index {entry.led_index}")
        if entry.verified: leds.add(entry.led_index)
    return errors


def save_profile(path: str | Path, entries: list[MappingEntry], serial_number: str = "") -> None:
    errors = validate(entries)
    if errors:
        raise ValueError("Invalid mapping profile:\n" + "\n".join(errors))
    payload = {"schema_version": PROFILE_VERSION, "device": "ANT Esports MK1300 V2",
               "serial_number": serial_number,
               "entries": [asdict(item) for item in entries]}
    Path(path).write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_profile(path: str | Path) -> list[MappingEntry]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if payload.get("schema_version") != PROFILE_VERSION:
        raise ValueError("Unsupported mapping profile schema")
    entries = [MappingEntry(str(x["virtual_key"]), str(x["physical_key"]),
                            int(x["led_index"]), bool(x.get("verified", False)))
               for x in payload["entries"]]
    errors = validate(entries)
    if errors:
        raise ValueError("Invalid mapping profile:\n" + "\n".join(errors))
    return entries


def profile_serial(path: str | Path) -> str:
    """Read the device identity stored with a mapping profile."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if payload.get("schema_version") != PROFILE_VERSION:
        raise ValueError("Unsupported mapping profile schema")
    return str(payload.get("serial_number", ""))
