# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec para empacotamento --onedir do Robô Polare."""

from pathlib import Path
from PyInstaller.utils.hooks import collect_all

spec_dir = Path(SPECPATH).resolve()
project_root = spec_dir.parent

ctk_datas, ctk_binaries, ctk_hiddenimports = collect_all("customtkinter")

datas = [
    (str(project_root / "assets" / "icon.ico"), "assets"),
] + ctk_datas

binaries = [] + ctk_binaries

hiddenimports = [
    "robo_polare",
    "robo_polare.main",
] + ctk_hiddenimports

a = Analysis(
    [str(project_root / "Robo_Polare.py")],
    pathex=[str(project_root / "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="RoboPolare",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(project_root / "assets" / "icon.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="RoboPolare",
)
