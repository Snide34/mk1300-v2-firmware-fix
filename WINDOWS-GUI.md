# MK1300 V2 Windows Control Center

A native Windows desktop GUI for the Ant Esports MK1300 V2. The app uses Tkinter and the original HID protocol/pattern modules.

## Build a standalone Windows EXE (for developers)

1. On a Windows build PC, install Python 3.10+ and optionally Inno Setup 6.
2. Extract this repository.
3. Double-click `windows/build-standalone.bat`.
4. The portable, single-file app is created at `dist/MK1300-Control-Center.exe`.
5. If Inno Setup 6 is installed, the script also creates `installer-output/MK1300-Control-Center-Setup-1.2.0.exe`.

**The build PC needs Python. The computer that runs the finished EXE does not.** PyInstaller embeds the Python runtime and required modules in the executable. The build must run on Windows; PyInstaller does not cross-compile Windows executables from Linux.

## Features

- Pattern browser with search and category filtering.
- Per-pattern brightness and Apply brightness action.
- Custom per-key colour painter with brightness control.
- On-board hardware effect mode, speed, brightness and colour mode.
- HID interface inventory and direct MK1300 LED-index-to-physical-key mapping recovery.
- Device connection and operation log.

The Windows GUI does not include a keyboard keymap editor. See [RGB-RECOVERY.md](RGB-RECOVERY.md) for the mapping workflow and protocol limits.

## Hardware

Connect the keyboard directly by USB. The app opens the vendor HID interface using `hidapi` and the Windows built-in HID stack. Close other keyboard configuration utilities before connecting.

Hardware communication should be tested on the actual MK1300 V2. The effect selector exposes firmware mode numbers supported by the original protocol; mapping editor values are raw protocol bytes.

## Build it without installing Python on your own PC

The repository includes `.github/workflows/build-windows-gui.yml`. Push the source to your GitHub repository, open **Actions → Build MK1300 Windows GUI → Run workflow**, and wait for the run to finish. Download the `MK1300-Control-Center-Windows` artifact from that run. GitHub's Windows runner performs the Python/PyInstaller build; your own PC only downloads and runs the resulting EXE.
