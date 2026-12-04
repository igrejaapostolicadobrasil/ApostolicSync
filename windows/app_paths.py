import os
import shutil
from pathlib import Path


APP_NAME = "ApostolicSync"


def get_app_data_dir():
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        base = Path(local_app_data)
    else:
        base = Path.home() / "AppData" / "Local"
    return base / APP_NAME


def ensure_app_data():
    destination = get_app_data_dir()
    legacy_data = Path(__file__).resolve().parent / "data"
    legacy_logs = Path(__file__).resolve().parent / "logs"

    destination.mkdir(parents=True, exist_ok=True)
    logs = destination / "logs"
    logs.mkdir(parents=True, exist_ok=True)

    for filename in ("church.db", "exported_files.json"):
        source = legacy_data / filename
        target = destination / filename
        if source.is_file() and not target.exists():
            shutil.copy2(source, target)

    if legacy_logs.is_dir():
        for source in legacy_logs.iterdir():
            target = logs / source.name
            if source.is_file() and not target.exists():
                shutil.copy2(source, target)

    return destination


def get_database_path():
    return ensure_app_data() / "church.db"


def get_export_index_path():
    return ensure_app_data() / "exported_files.json"


def get_logs_directory():
    return ensure_app_data() / "logs"
