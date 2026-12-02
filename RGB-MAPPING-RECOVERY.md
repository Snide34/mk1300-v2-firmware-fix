# MK1300 V2 RGB Mapping Recovery

This project documents and packages a Windows utility for correcting the RGB LED association on the ANT Esports MK1300 V2. It targets the lighting addresses only. It does not repair keyboard input, alter keycodes, write keymap layers, flash firmware, or issue factory-reset commands.

## What was found

- The keyboard exposes a vendor HID configuration interface: VID `36AE`, PID `FE9C`, interface 2, usage page `FF00`, usage `02` on the observed unit.
- The driver sends the manufacturer's per-LED RGB command using a direct LED index. The final RGB recovery path maps a physical MK1300 key to that index; it does not use the MK4100 index as the hardware address.
- The operator visually confirmed the initial direct sequence: LED 28 → Esc, 29 → 1, 30 → 2, 31 → 3, 32 → 4, 33 → 5, 34 → 6. The rest of the included full-layout profile reflects the operator-supplied mapping table. Users should validate their own hardware revision visually before applying a profile.
- HID acknowledgements show that a report was exchanged. They do not prove which physical LED illuminated.
- The protocol path inspected here exposes RGB writes and acknowledgements, but no command to read an LED's current RGB value back from the keyboard.

The bundled profile is `mk1300/default_led_mapping.json`. Its device serial number is intentionally blank so this public copy does not identify one person's keyboard. The Control Center can still bind an imported or saved profile to a serial locally.

## Download

The checked-in standalone files are under `dist/`:

1. `MK1300-Control-Center-CapsSnapshot.exe` — the Windows GUI, including direct RGB mapping, software animations, profiles, software text macros, and guarded Base/Fn key-layer editing.
2. `MK1300-Caps-Lock-Monitor.exe` — a small hidden companion that polls Windows Caps Lock while the GUI is closed.
3. `Start-MK1300-Caps-Lock-Monitor.bat` — launches the companion from the same folder or `%APPDATA%\mk1300-linux`.

Python is required only to build the executables, not to run them.

## Setup

1. Connect the MK1300 V2 and run `MK1300-Control-Center-CapsSnapshot.exe`.
2. Check or import the direct LED-to-physical-key mapping on **RGB mapping recovery**. Confirm uncertain positions visually with **Test LED**.
3. Choose the software lighting pattern or custom colours you want and apply them. The Control Center saves the Caps key's last software RGB colour to `%APPDATA%\mk1300-linux\caps_monitor.json`.
4. Put `MK1300-Caps-Lock-Monitor.exe` beside the BAT file, or copy the helper to `%APPDATA%\mk1300-linux\MK1300-Caps-Lock-Monitor.exe`.
5. Run the BAT to start the monitor. To run it after each sign-in, copy the BAT into the per-user Startup folder (`Win+R`, type `shell:startup`, press Enter).
6. The monitor writes a temporary RGB snapshot to `%APPDATA%\mk1300-linux\caps_monitor_snapshot.json` when Caps Lock turns on, sets the mapped LED to white, then restores the saved RGB when Caps Lock turns off. It removes the snapshot after a successful restore.

If there is no saved Caps colour profile, the monitor waits instead of guessing a colour. That avoids the previous Sunset Dusk fallback, which restored Caps to red (`245, 12, 0`) even when that was not the selected colour.

Logs are written to `%APPDATA%\mk1300-linux\caps_monitor.log`. Remove the BAT from Startup and end `MK1300-Caps-Lock-Monitor` in Task Manager to disable it.

## Caps colour snapshot limits

The snapshot is the last RGB value known to the Control Center. The keyboard protocol does not provide RGB readback, so no software can capture an arbitrary colour set by an unrelated RGB application unless that application also writes its value into the shared profile. The monitor must run in the background to observe Caps Lock changes. It does not run in keyboard firmware.

The helper restores a static RGB value. It cannot resume a hardware animation at its exact phase for one key, and software-driven animations require the Control Center to remain open. Use the helper with a static software lighting state when exact colour restoration matters.

## Build from source

On Windows with Python and PyInstaller available, run:

```bat
windows\build-rgb-recovery.bat
```

This builds the GUI and monitor as one-file Windows executables and copies the startup BAT into `dist/`.

## Safety scope

- No firmware flashing or factory reset is part of this project.
- RGB mapping writes affect LED colour data only.
- Base/Fn key-layer tools are separate, explicitly confirmed operations; they are not needed for RGB recovery.
- Do not treat HID response text as visual confirmation. Observe the keyboard and record verified mappings.
