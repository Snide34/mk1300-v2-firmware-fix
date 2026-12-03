# ANT Esports MK1300 V2 RGB Mapping Recovery

A Windows utility for correcting which physical MK1300 V2 key receives each RGB colour. It uses the keyboard's direct LED indices and a physical-key mapping profile to route custom colours and software lighting effects to the intended keys.

This project addresses an RGB association problem. Keyboard input was already working; this utility does not repair input or change how keys type.

## The problem and the fix

On the affected keyboard, RGB commands worked, but software's assumed key-to-LED associations did not match the physical LEDs. This made colours land on the wrong keys or left parts of the layout behaving incorrectly. The exact historical cause of the mismatch has not been established.

The recovery path uses an explicit mapping from a physical MK1300 key to its MK1300 LED index. It applies colours through those direct indices. MK4100 layout indices were useful as a comparison during discovery, but they are not the RGB addresses used by the final MK1300 mapping. The first seven addresses were visually checked by the operator: `28→Esc`, `29→1`, `30→2`, `31→3`, `32→4`, `33→5`, and `34→6`. Other bundled entries are based on the operator-provided mapping and are not presented as independently measured by the project author.

## What the utility offers

- Test a direct LED index with a selected colour, then record the physical key seen by the user.
- Import, export, validate, and apply JSON mapping profiles.
- Route custom per-key colours, selected lighting patterns, and software-driven animation frames through the direct MK1300 map.
- Keep the keyboard's existing onboard lighting effects available. Onboard hardware effects use the firmware's own mapping and are not corrected by this software map.
- Optionally run the Caps Lock colour helper, which turns the mapped Caps LED white while Caps Lock is on and restores the last theme colour saved by this project's Control Center, including a theme change made while Caps Lock is on.
- Source includes additional controller features such as profiles, macros, and Base/Fn layer controls. They are separate from RGB mapping; key-layer writes are not part of RGB recovery.

## Download and run

The ready-to-run Windows files are in [`dist/`](dist/):

- [`MK1300-Control-Center-CapsSnapshot.exe`](dist/MK1300-Control-Center-CapsSnapshot.exe) — Control Center.
- [`MK1300-Caps-Lock-Monitor.exe`](dist/MK1300-Caps-Lock-Monitor.exe) and [`Start-MK1300-Caps-Lock-Monitor.bat`](dist/Start-MK1300-Caps-Lock-Monitor.bat) — optional Caps Lock helper.

Python is not needed to run these executables. To build them from source on Windows, run [`windows/build-rgb-recovery.bat`](windows/build-rgb-recovery.bat) with Python and PyInstaller installed.

## Mapping workflow

1. Connect the MK1300 V2 and open **RGB mapping recovery**.
2. Choose an LED index, select a test colour, and press **Test LED**.
3. Look at the keyboard and note which physical key changed. The HID reply only confirms a report exchange; it does not identify the illuminated key.
4. Record the physical key, validate the profile, and export a backup before applying the map to lighting.
5. Import or export profiles using `led_index_to_physical_key` JSON. The public default profile has no serial number so it does not identify an individual keyboard.

See [RGB-MAPPING-RECOVERY.md](RGB-MAPPING-RECOVERY.md) for the detailed scope, evidence, and limits.

## Important limits

- The driver can send RGB writes but cannot read the current per-LED colour back from the keyboard. A successful HID acknowledgement is not visual verification.
- The bundled mapping combines the operator's confirmed initial sequence with the rest of the operator-supplied layout. Check it against your own keyboard before relying on every entry; hardware revisions may differ.
- Software animations stream colour frames, so the Control Center must stay open while they run. The mapping does not alter animation behavior built into keyboard firmware.
- The keyboard does not expose live RGB readback. The Caps helper tracks palette colours applied through this project's Control Center; it cannot discover a colour chosen in the manufacturer's separate controller or another RGB app, or restore the exact phase of an animation.
- No firmware flashing, factory reset, or keymap write is part of RGB recovery. No camera-based detection is used.

## Safety and attribution

RGB recovery sends per-LED colour data only. Firmware/bootloader commands are blocked in the driver. Base/Fn layer editing is a separate feature and is not required for this project.

This project builds on [Yash's MK1300 V2 RGB project](https://github.com/kickTROLL/mk1300v2_RGB). See [NOTICE](NOTICE) and [LICENSE](LICENSE) for attribution and license terms.
