import json
import urllib.error
import urllib.request
from urllib.parse import urlencode

from .app_info import APP_VERSION


API_URL = "https://apostolicsync-api.onrender.com/api/updates/windows"
USER_AGENT = "ApostolicSync-Updater"


class UpdateError(Exception):
    pass


class UpdateManager:

    def __init__(self, current_version=APP_VERSION):
        self.current_version = str(current_version)

    def check_for_update(self):
        query = urlencode({
            "current_version": self.current_version
        })
        url = f"{API_URL}?{query}"

        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
            }
        )

        try:
            with urllib.request.urlopen(request, timeout=25) as response:
                data = json.loads(response.read().decode("utf-8"))

        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            raise UpdateError(f"API de atualizações: HTTP {error.code}")

        except (urllib.error.URLError, TimeoutError) as error:
            raise UpdateError(
                f"Não foi possível consultar atualizações: {error}"
            )

        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise UpdateError(
                f"A API retornou uma resposta inválida: {error}"
            )

        if not isinstance(data, dict):
            raise UpdateError("Resposta inválida da API.")

        if not data.get("update_available", False):
            return None

        release = data.get("release")
        if not isinstance(release, dict):
            raise UpdateError(
                "A API informou uma atualização sem dados da versão."
            )

        version = str(
            release.get("version") or data.get("latest_version") or ""
        ).strip()

        if not version:
            raise UpdateError("A versão publicada não foi informada.")

        return {
            "version": version,
            "notes": str(
                release.get("description") or
                "Não foram informadas novidades."
            ),
            "published_at": str(release.get("release_date") or ""),
        }
