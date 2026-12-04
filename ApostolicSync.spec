# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path
import importlib.util
from PyInstaller.utils.hooks import collect_submodules

ROOT = Path.cwd()

datas = []

branding_dir = ROOT / "branding"
if not branding_dir.is_dir():
    raise FileNotFoundError(f"Pasta branding não encontrada: {branding_dir}")

datas.append((str(branding_dir), "branding"))

version_file = ROOT / "version.json"
if not version_file.is_file():
    raise FileNotFoundError(f"version.json não encontrado: {version_file}")

datas.append((str(version_file), "."))

# Servidor FastAPI: arquivos Python carregados dinamicamente pelo Uvicorn
for file in (ROOT / "windows" / "server").glob("*.py"):
    datas.append((str(file), "windows/server"))

# Dados iniciais: serão copiados para LOCALAPPDATA apenas se ainda não existirem
for filename in ("church.db", "exported_files.json"):
    file = ROOT / "windows" / "data" / filename
    if file.is_file():
        datas.append((str(file), "windows/data"))

# Módulos carregados dinamicamente
hiddenimports = [
    "windows.app_paths",
    "sqlite3",
    "_sqlite3",
]

for package in (
    "fastapi",
    "uvicorn",
    "starlette",
    "pydantic",
    "websockets",
    "h11",
):
    if importlib.util.find_spec(package) is not None:
        hiddenimports += collect_submodules(package)

a = Analysis(
    ["apostolicsync_launcher.py"],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "test", "unittest"],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="ApostolicSync",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    icon=str(ROOT / "branding" / "apostolicsync.ico"),
    console=False,
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="ApostolicSync",
)


