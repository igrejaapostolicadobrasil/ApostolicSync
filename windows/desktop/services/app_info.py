import json
import sys
from pathlib import Path

APP_NAME = "ApostolicSync"
DEVELOPER = "Igreja Apostólica do Brasil"
DOWNLOADS_URL = "https://apostolicsync-api.onrender.com/downloads"

if getattr(sys, "frozen", False):
    VERSION_FILE = Path(sys._MEIPASS) / "version.json"
else:
    VERSION_FILE = Path(__file__).resolve().parents[3] / "version.json"

try:
    with VERSION_FILE.open("r", encoding="utf-8") as file:
        version_data = json.load(file)

    APP_VERSION = str(version_data["version"]).strip()

    if not APP_VERSION:
        raise ValueError("A versão está vazia.")

except (OSError, ValueError, TypeError, KeyError) as error:
    raise RuntimeError(
        f"Não foi possível identificar a versão do ApostolicSync: {error}"
    ) from error
