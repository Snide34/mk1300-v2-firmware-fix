# MK1300 V2 Direct RGB LED Mapping

The RGB mapping page works directly with MK1300 V2 LED indices and physical MK1300 keys. It does not use another keyboard's virtual layout and never writes keymaps.

## Workflow

1. Connect the MK1300 V2 and scan HID interfaces if needed.
2. Enter an MK1300 LED index and click **Test LED**. The utility sets the previous test index to black before testing the next index during the same session, helping distinguish adjacent tests.
3. Identify the physical MK1300 key that lights, select that key, and click **Record LED → key**.
4. The bundled direct LED profile loads automatically. Import a profile to replace it, or export the current one to save the observed index-to-key associations. Import accepts only `led_index_to_physical_key` profiles and checks the keyboard serial when available.
5. Lighting patterns, custom colours, and software animations route each physical key's colour to its confirmed LED index. The application sends software animation frames while it remains open. Physical keys without a verified binding stay dark.
6. **On-board hardware effects still use the keyboard firmware's built-in LED mapping** and cannot use the software profile.

The user visually checked this starting sequence: 28→Esc, 29→1, 30→2, 31→3, 32→4, 33→5, and 34→6. The public default profile also contains the user's supplied mappings for the rest of the layout; visually verify uncertain entries on your own unit before relying on them. Only entries marked verified are used by mapped lighting.

## Limits

- The keyboard does not provide RGB state readback through this driver. Testing changes lighting state; reapply the previous lighting effect afterward if needed.
- A HID response confirms a report was exchanged, not that a particular LED visibly changed. Physical observation is the confirmation step.
- The workflow does not modify HID input, keycodes, keymap layers, firmware, or factory settings.

## Build

Run `windows\build-standalone.bat` on Windows to create a standalone executable in `dist`.
