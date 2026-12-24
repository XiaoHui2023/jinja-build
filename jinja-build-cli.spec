# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 规格：主入口（src）onefile 单可执行文件。

构建入口：仓库根执行 ./tools/pack.sh 或 tools/pack.bat（内部用 .venv 跑 PyInstaller；Linux 上再跑 staticx）。
"""
from __future__ import annotations

from pathlib import Path
import sys

from PyInstaller.building.api import EXE, PYZ
from PyInstaller.building.build_main import Analysis
from PyInstaller.utils.hooks import collect_submodules

block_cipher = None


repo_root = Path(SPECPATH).resolve()
sys.path.insert(0, str(repo_root / "tools"))
from release_notices import NOTICE_DIR, stage_notices

entry = repo_root / "src" / "__main__.py"
external_model_packages = ("rich",)

a = Analysis(
    [str(entry)],
    pathex=[str(repo_root / "src")],
    binaries=[],
    datas=[],
    # External models run after the module graph has been frozen.
    hiddenimports=["graphlib", *(name for package in external_model_packages
                                for name in collect_submodules(package))],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

notices = repo_root / "build" / NOTICE_DIR
stage_notices(notices, [name for name, *_ in a.pure], a.binaries, external_model_packages)
a.datas += [
    (f"{NOTICE_DIR}/{path.relative_to(notices).as_posix()}", str(path), "DATA")
    for path in sorted(notices.rglob("*")) if path.is_file()
]

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="jinja-build",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
