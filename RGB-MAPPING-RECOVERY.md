# MK1300 V2 RGB Mapping Recovery

## Scope

This is a software-side RGB mapping workaround for the ANT Esports MK1300 V2. It is intended for a keyboard whose key input works but whose RGB colours are routed to the wrong physical keys. It does not repair HID input, change keycodes, flash firmware, reset the keyboard, or write a keymap as part of RGB recovery.

## Findings and evidence

- The observed keyboard enumerated as VID `36AE`, PID `FE9C`; its vendor configuration interface was interface 2, usage page `FF00`, usage `02`. Windows may enumerate multiple interfaces for the same device.
- The RGB path sends a per-LED colour command addressed by an MK1300 LED index. The correction is an explicit mapping from physical MK1300 key to that direct LED index. MK4100 indices belong to the comparison layout and are not used as the final device RGB address.
- The operator visually confirmed this initial sequence: LED 28 → Esc, 29 → 1, 30 → 2, 31 → 3, 32 → 4, 33 → 5, 34 → 6. Remaining bundled entries come from the operator-provided mapping. They have not all been independently measured by the project author.
- A successful HID reply shows that a report was exchanged. It cannot prove which physical LED visibly changed. The driver has no RGB-state readback command.
- The software's mapping routes direct colour writes and software-generated lighting frames. The keyboard's built-in hardware effects continue to use the firmware's own mapping.

The exact historical cause of the key/LED mismatch is unknown. The project fixes the observed software association by explicitly routing each mapped physical key to its MK1300 LED index; it does not claim to repair or replace keyboard firmware.

## Mapping profile

The profile is [`mk1300/default_led_mapping.json`](mk1300/default_led_mapping.json), with `mapping_kind` set to `led_index_to_physical_key`. Its serial number is blank in this public copy to avoid publishing an individual's device identifier. The Control Center can associate a local profile with the connected serial when available.

The default file contains the mapping supplied during this recovery. The `verified` field is profile metadata supplied with those entries; it should not be read as a claim that the project author visually tested every LED. Confirm uncertain entries on the target device with **Test LED**, record the visible physical key, and export a profile backup.

## Included Windows files

- `dist/MK1300-Control-Center-CapsSnapshot.exe` — mapping recovery, pattern/custom colour controls, software animations, and the broader Control Center features.
- `dist/MK1300-Caps-Lock-Monitor.exe` with `dist/Start-MK1300-Caps-Lock-Monitor.bat` — optional background Caps Lock colour helper.

Python is needed only to build the executables, not to run them.

## Caps Lock colour helper

When you click **Apply pattern**, after the device write succeeds the Control Center overwrites `restore_rgb` in `%APPDATA%\mk1300-linux\caps_monitor.json` with the Caps key's colour from that pattern (including brightness). The monitor reads that current value directly: Caps Lock on writes white; Caps Lock off writes the latest `restore_rgb`. There is no older per-toggle colour snapshot to override a newly applied pattern. The BAT only starts the monitor; it does not store the colour. Run the BAT at sign-in so the monitor can watch Caps Lock.

When Caps Lock turns on, the helper writes white to the mapped Caps LED and saves a temporary copy of the stored RGB value. When Caps Lock turns off, it restores that saved RGB value. Logs are at `%APPDATA%\mk1300-linux\caps_monitor.log`. Remove the BAT from Startup and stop the monitor process to disable it.

The helper does not run in keyboard firmware; it must be running in Windows. Because the keyboard does not report current RGB values, the saved colour comes from the pattern the Control Center applied, not a live read of the LED. It cannot detect theme changes made only in the manufacturer's separate controller or another RGB app, nor resume a hardware or software animation at the same phase. For predictable restore, apply the theme through this Control Center and use a static software lighting state.

## Build

On Windows with Python and PyInstaller installed, run:

```bat
windows\build-rgb-recovery.bat
```

## Safety

- RGB mapping writes only LED colour data.
- Firmware/bootloader writes and factory reset are not part of the RGB recovery path; firmware/bootloader command `0x55` is blocked in the driver.
- Base/Fn key-layer editing is a separate function and is not needed to recover RGB mapping.
- Test results require visual confirmation at the keyboard; don't treat report acknowledgements as physical LED identification.
