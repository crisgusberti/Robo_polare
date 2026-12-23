# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec para empacotamento --onedir do Robô Polare."""

from pathlib import Path
from PyInstaller.utils.hooks import collect_all

spec_dir = Path(SPECPATH).resolve()
project_root = spec_dir.parent

ctk_datas, ctk_binaries, ctk_hiddenimports = collect_all("customtkinter")
sel_datas, sel_binaries, sel_hiddenimports = collect_all("selenium")
cert_datas, cert_binaries, cert_hiddenimports = collect_all("certifi")

datas = (
    [(str(project_root / "assets" / "icon.ico"), "assets")]
    + ctk_datas
    + sel_datas
    + cert_datas
)

binaries = [] + ctk_binaries + sel_binaries + cert_binaries

hiddenimports = (
    [
        "robo_polare",
        "robo_polare.main",
        "selenium.webdriver.chrome.webdriver",
        "selenium.webdriver.chrome.service",
        "selenium.webdriver.chrome.options",
        "selenium.webdriver.edge.webdriver",
        "selenium.webdriver.edge.service",
        "selenium.webdriver.edge.options",
        "selenium.webdriver.common.selenium_manager",
    ]
    + ctk_hiddenimports
    + sel_hiddenimports
    + cert_hiddenimports
)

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
    version=str(project_root / "build" / "version_info.txt"),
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
