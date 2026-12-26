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
    a.binaries,
    a.datas,
    [],
    name='MAXI-Player-Windows-x64',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
)
