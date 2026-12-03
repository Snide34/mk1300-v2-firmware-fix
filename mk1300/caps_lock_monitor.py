"""Small hidden Windows companion that keeps the mapped Caps LED in sync."""
from __future__ import annotations

import ctypes
import json
import os
import sys
import time
from datetime import datetime

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

from mk1300.config import CONFIG_DIR  # noqa: E402
from mk1300.driver import HIDDriver  # noqa: E402
from mk1300.rgb_mapping import MAX_LED_INDEX  # noqa: E402


CONFIG_PATH = os.path.join(CONFIG_DIR, "caps_monitor.json")
SNAPSHOT_PATH = os.path.join(CONFIG_DIR, "caps_monitor_snapshot.json")
LOG_PATH = os.path.join(CONFIG_DIR, "caps_monitor.log")
_MUTEX_HANDLE = None


def log(message: str) -> None:
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(LOG_PATH, "a", encoding="utf-8") as stream:
            stream.write(f"{datetime.now().astimezone().isoformat(timespec='seconds')}  {message}\n")
    except OSError:
        pass


def load_config() -> dict:
    if not os.path.isfile(CONFIG_PATH):
        raise FileNotFoundError("No saved Caps RGB baseline yet. Apply the desired lighting in the Control Center first.")
    with open(CONFIG_PATH, "r", encoding="utf-8-sig") as stream:
        payload = json.load(stream)
    if payload.get("schema_version") != 1 or payload.get("device") != "ANT Esports MK1300 V2":
        raise ValueError("Unsupported background Caps monitor config.")
    led = payload.get("led_index")
    if type(led) is not int or not 0 <= led <= MAX_LED_INDEX:
        raise ValueError(f"Invalid Caps LED index: {led!r}")
    rgb = payload.get("restore_rgb", [0, 0, 0])
    if (not isinstance(rgb, list) or len(rgb) != 3
            or any(type(channel) is not int or not 0 <= channel <= 255 for channel in rgb)):
        raise ValueError("restore_rgb must contain three RGB channel values (0..255).")
    payload["restore_rgb"] = rgb
    payload["serial_number"] = str(payload.get("serial_number", "") or "")
    return payload


def read_snapshot(serial_number: str, led_index: int):
    try:
        with open(SNAPSHOT_PATH, "r", encoding="utf-8-sig") as stream:
            payload = json.load(stream)
        rgb = payload.get("rgb")
        if (payload.get("serial_number") == serial_number and payload.get("led_index") == led_index
                and isinstance(rgb, list) and len(rgb) == 3
                and all(type(channel) is int and 0 <= channel <= 255 for channel in rgb)):
            return tuple(rgb)
    except (OSError, ValueError, TypeError):
        pass
    return None


def save_snapshot(serial_number: str, led_index: int, rgb: tuple[int, int, int]) -> None:
    os.makedirs(CONFIG_DIR, exist_ok=True)
    temporary = SNAPSHOT_PATH + ".tmp"
    with open(temporary, "w", encoding="utf-8") as stream:
        json.dump({"schema_version": 1, "serial_number": serial_number,
                   "led_index": led_index, "rgb": list(rgb)}, stream, indent=2)
    os.replace(temporary, SNAPSHOT_PATH)


def clear_snapshot() -> None:
    try:
        os.remove(SNAPSHOT_PATH)
    except FileNotFoundError:
        pass


def caps_lock_on() -> bool:
    return bool(ctypes.windll.user32.GetKeyState(0x14) & 1)


def run() -> None:
    global _MUTEX_HANDLE
    if os.name != "nt":
        raise RuntimeError("This background monitor is for Windows only.")
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.argtypes = (ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p)
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    _MUTEX_HANDLE = kernel32.CreateMutexW(None, True, "Local\\MK1300CapsLockMonitor")
    if not _MUTEX_HANDLE:
        raise ctypes.WinError(ctypes.get_last_error())
    if ctypes.get_last_error() == 183:
        log("Another monitor instance is already active; exiting this copy.")
        return
    config = None
    while config is None:
        try:
            config = load_config()
        except FileNotFoundError:
            log("Waiting for a saved Caps LED colour. Apply the desired lighting in the Control Center.")
            time.sleep(3)
    expected_serial = config["serial_number"]
    led_index = config["led_index"]
    restore_rgb = tuple(config["restore_rgb"])
    config_mtime = os.stat(CONFIG_PATH).st_mtime_ns if os.path.isfile(CONFIG_PATH) else None
    log(f"Monitor started; Caps LED index {led_index}; expected serial {expected_serial or '(not specified)'}.")

    while True:
        driver = HIDDriver(on_log=lambda message: log(str(message)))
        try:
            info = driver.connect()
            actual_serial = str(info.get("serial_number", "") or "")
            if expected_serial and actual_serial != expected_serial:
                raise RuntimeError(f"Connected keyboard serial {actual_serial or '(not reported)'} does not match {expected_serial}.")
            log(f"Connected to MK1300; serial {actual_serial or '(not reported)'}.")
            previous = None
            while True:
                state = caps_lock_on()
                if os.path.isfile(CONFIG_PATH):
                    try:
                        changed_at = os.stat(CONFIG_PATH).st_mtime_ns
                        if changed_at != config_mtime:
                            updated = load_config()
                            if updated["serial_number"] == expected_serial:
                                old_led_index = led_index
                                old_restore_rgb = restore_rgb
                                led_index = updated["led_index"]
                                restore_rgb = tuple(updated["restore_rgb"])
                                log(f"Reloaded saved Caps LED {led_index} and restore colour.")
                                if previous is True:
                                    # A newly applied theme replaces the previous restore
                                    # colour even while Caps Lock is on.
                                    if old_led_index != led_index:
                                        old_rgb = read_snapshot(expected_serial, old_led_index) or old_restore_rgb
                                        driver.set_key_color(old_led_index, *old_rgb)
                                    save_snapshot(expected_serial, led_index, restore_rgb)
                                    driver.set_key_color(led_index, 255, 255, 255)
                                else:
                                    # Discard a snapshot left by an interrupted/older toggle.
                                    # The latest applied theme is now the restore baseline.
                                    clear_snapshot()
                            else:
                                log("Ignored Caps monitor config for a different keyboard serial.")
                            config_mtime = changed_at
                    except Exception as error:
                        log(f"Could not reload Caps monitor config: {error}")
                if state != previous:
                    if state:
                        saved_rgb = read_snapshot(expected_serial, led_index) or restore_rgb
                        save_snapshot(expected_serial, led_index, saved_rgb)
                        driver.set_key_color(led_index, 255, 255, 255)
                        log(f"Caps Lock is on; saved pre-toggle RGB {saved_rgb}, then set mapped LED white.")
                    elif previous is True:
                        saved_rgb = read_snapshot(expected_serial, led_index) or restore_rgb
                        driver.set_key_color(led_index, *saved_rgb)
                        clear_snapshot()
                        log(f"Caps Lock is off; restored saved pre-toggle RGB {saved_rgb}.")
                    previous = state
                time.sleep(0.10)
        except Exception as error:
            log(f"Monitor connection/write error: {error}; retrying in 5 seconds.")
            try:
                driver.disconnect()
            except Exception:
                pass
            time.sleep(5)


if __name__ == "__main__":
    try:
        run()
    except Exception as error:
        log(f"Monitor stopped: {error}")
