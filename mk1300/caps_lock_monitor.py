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
            last_config_status = None
            while True:
                state = caps_lock_on()
                try:
                    # Read the current baseline directly. The Control Center replaces this
                    # file after Apply Pattern succeeds; no old toggle snapshot is used.
                    updated = load_config()
                    if updated["serial_number"] == expected_serial:
                        new_led_index = updated["led_index"]
                        new_restore_rgb = tuple(updated["restore_rgb"])
                        if new_led_index != led_index or new_restore_rgb != restore_rgb:
                            old_led_index = led_index
                            old_restore_rgb = restore_rgb
                            led_index = new_led_index
                            restore_rgb = new_restore_rgb
                            log(f"Loaded latest applied theme for Caps LED {led_index}: {restore_rgb}.")
                            if state:
                                if old_led_index != led_index:
                                    driver.set_key_color(old_led_index, *old_restore_rgb)
                                driver.set_key_color(led_index, 255, 255, 255)
                        last_config_status = None
                    else:
                        if last_config_status != "serial mismatch":
                            log("Ignored Caps monitor config for a different keyboard serial.")
                        last_config_status = "serial mismatch"
                except Exception as error:
                    status = f"config error: {error}"
                    if last_config_status != status:
                        log(f"Could not reload Caps monitor config: {error}")
                    last_config_status = status
                if state != previous:
                    if state:
                        driver.set_key_color(led_index, 255, 255, 255)
                        log("Caps Lock is on; set mapped LED white.")
                    elif previous is True:
                        driver.set_key_color(led_index, *restore_rgb)
                        log(f"Caps Lock is off; restored latest applied theme colour {restore_rgb}.")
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
