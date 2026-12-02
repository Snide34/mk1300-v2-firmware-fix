# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec for MK1300 Windows CLI installer.
Build on a Windows machine with:
    pyinstaller mk1300-win.spec
"""

block_cipher = None

a = Analysis(
    ["mk1300-win.py"],
    pathex=["."],
    binaries=[],
    datas=[
        # Python modules are collected by Analysis through mk1300.cli. Do not
        # copy them as data as well: duplicate .py files can shadow the
        # bytecode archive in a one-file build.
        ("resources/antrgb.svg",     "resources"),
        ("LICENSE",                  "."),
        ("NOTICE",                   "."),
        ("README.md",                "."),
    ],
    # hidapi installs the importable module as `hid`; `hidapi` is the package
    # distribution name, not a module.
    hiddenimports=["hid"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # Exclude Linux-only / GTK4 UI modules to keep the exe small
        "gi",
        "cairo",
        "gi.repository",
        "gi.repository.Gtk",
        "gi.repository.Adw",
        "gi.repository.Gdk",
        "gi.repository.GLib",
        "gi.repository.GObject",
        "mk1300.ui",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="mk1300-win",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,          # CLI app — keep console window open
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,             # Add .ico here if you have one: icon="resources/antrgb.ico"
)
