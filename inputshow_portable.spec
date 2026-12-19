# -*- mode: python ; coding: utf-8 -*-

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(SPEC)))
from build_trim import trim_analysis  # noqa: E402

UPX_ENABLED = os.environ.get("UPX_NO") != "1"

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[('ips.ico', '.'), ('ips.png', '.')],
    hiddenimports=['pynput.keyboard._win32', 'pynput.mouse._win32'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['PyQt5.QtWebEngineWidgets', 'PyQt5.QtWebEngineCore', 'PyQt5.QtQuick', 'PyQt5.QtQml', 'PyQt5.QtMultimedia', 'PyQt5.QtMultimediaWidgets', 'PyQt5.QtBluetooth', 'PyQt5.QtDesigner', 'PyQt5.QtHelp', 'PyQt5.QtLocation', 'PyQt5.QtNfc', 'PyQt5.QtPositioning', 'PyQt5.QtSerialPort', 'PyQt5.QtSql', 'PyQt5.QtTest', 'PyQt5.QtWebChannel', 'PyQt5.QtWebSockets', 'PyQt5.QtXml', 'PyQt5.QtXmlPatterns', 'PyQt5.QtSvg', 'PyQt5.QtDBus', 'matplotlib', 'numpy', 'scipy', 'PIL', 'tkinter', 'unittest', 'pydoc'],
    noarchive=False,
    optimize=0,
)
a.binaries, a.datas = trim_analysis(a.binaries, a.datas)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='inputshow_portable',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=UPX_ENABLED,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['ips.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=UPX_ENABLED,
    upx_exclude=[],
    name='inputshow_portable',
)
