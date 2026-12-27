# -*- mode: python ; coding: utf-8 -*-
import os, sys
sys.path.insert(0, SPECPATH)
from PyInstaller.utils.hooks import collect_submodules

hidden = collect_submodules('ui') + collect_submodules('core') + [
    'ui.shell', 'ui.visualizer', 'ui.pro_features', 'ui.radio_catalog',
    'core.engine', 'pyaudiowpatch', 'mpv'
]

a = Analysis(
    ['main.py'],
    pathex=[SPECPATH],
    binaries=[('libmpv-2.dll', '.'), ('ffmpeg.exe', '.')],
    datas=[('themes', 'themes'), ('radio_ukraine.m3u8', '.'), ('radio_world.m3u8', '.')],
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='MAXI-Player',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon='app.ico',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name='MAXI-Player',
)
