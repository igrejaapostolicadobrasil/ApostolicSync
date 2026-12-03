import json
from pathlib import Path

APP_NAME = "ApostolicSync"
DEVELOPER = "Igreja Apostólica do Brasil"
DOWNLOADS_URL = "https://github.com/igrejaapostolicadobrasil/ApostolicSync-Updates"

VERSION_FILE = Path(__file__).resolve().parents[3] / "version.json"

try:
    with open(VERSION_FILE, "r", encoding="utf-8") as file:
        APP_VERSION = json.load(file).get("version", "1.0.0")
except (OSError, ValueError, TypeError):
    APP_VERSION = "1.0.0"
