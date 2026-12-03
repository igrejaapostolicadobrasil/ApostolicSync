
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from pathlib import Path

from .app_info import APP_VERSION


GITHUB_API = (
    "https://api.github.com/repos/"
    "igrejaapostolicadobrasil/"
    "ApostolicSync-Updates/releases/latest"
)

CURRENT_VERSION = APP_VERSION

USER_AGENT = "ApostolicSync-Updater"


class UpdateError(Exception):
    pass


class UpdateManager:

    def __init__(self, current_version=CURRENT_VERSION):
        self.current_version = current_version

    @staticmethod
    def parse_version(version):
        version = str(version).strip().lower()
        version = version.removeprefix("v")

        match = re.fullmatch(
            r"(\d+)\.(\d+)\.(\d+)",
            version
        )

        if not match:
            raise UpdateError(
                f"Versão inválida: {version}"
            )

        return tuple(map(int, match.groups()))

    def is_newer(self, remote_version):
        current = self.parse_version(self.current_version)
        remote = self.parse_version(remote_version)

        return remote > current

    def check_for_update(self):
        request = urllib.request.Request(
            GITHUB_API,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/vnd.github+json",
            }
        )

        try:
            with urllib.request.urlopen(
                request,
                timeout=15
            ) as response:
                release = json.loads(
                    response.read().decode("utf-8")
                )

        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None

            raise UpdateError(
                f"Erro do GitHub: HTTP {error.code}"
            )

        except (
            urllib.error.URLError,
            TimeoutError,
            json.JSONDecodeError
        ) as error:
            raise UpdateError(
                f"Não foi possível consultar atualizações: {error}"
            )

        if release.get("draft") or release.get("prerelease"):
            return None

        remote_version = release.get("tag_name", "")

        if not self.is_newer(remote_version):
            return None

        assets = release.get("assets", [])

        version_number = remote_version.strip().lower().removeprefix("v")

        expected_filename = (
            f"ApostolicSync-Setup-{version_number}.exe"
        )

        installer = next(
            (
                asset
                for asset in assets
                if asset.get("name", "").lower()
                == expected_filename.lower()
            ),
            None
        )

        if not installer:
            raise UpdateError(
                "A nova versão não possui instalador Windows."
            )

        digest = installer.get("digest", "")

        if not isinstance(digest, str):
            digest = ""

        if not re.fullmatch(r"sha256:[a-fA-F0-9]{64}", digest):
            digest = ""

        return {
            "version": remote_version,
            "name": release.get("name", remote_version),
            "notes": release.get("body", ""),
            "published_at": release.get("published_at", ""),
            "download_url": installer.get("browser_download_url", ""),
            "filename": installer.get("name", ""),
            "size": installer.get("size", 0),
            "sha256": digest.removeprefix("sha256:").lower(),
        }

    def download_update(self, update):
        url = update.get("download_url", "")
        filename = update.get("filename", "")
        version = update.get("version", "")
        expected_hash = update.get("sha256", "")
        expected_size = update.get("size", 0)

        # Validar versão
        try:
            parsed_version = self.parse_version(version)
        except UpdateError:
            raise UpdateError("Versão da atualização inválida.")

        version_number = ".".join(map(str, parsed_version))
        expected_filename = f"ApostolicSync-Setup-{version_number}.exe"

        if filename.lower() != expected_filename.lower():
            raise UpdateError("Nome do instalador não corresponde à versão.")

        # Validar URL e destino
        try:
            parsed_url = urlsplit(url)
        except ValueError:
            raise UpdateError("Endereço de download inválido.")

        expected_path = (
            "/igrejaapostolicadobrasil/"
            "ApostolicSync-Updates/releases/download/"
            f"v{version_number}/{expected_filename}"
        )

        if (
            parsed_url.scheme != "https"
            or parsed_url.hostname != "github.com"
            or parsed_url.port not in (None, 443)
            or parsed_url.username is not None
            or parsed_url.password is not None
            or parsed_url.path.lower() != expected_path.lower()
            or parsed_url.query
            or parsed_url.fragment
        ):
            raise UpdateError("Endereço de download não confiável.")

        # Validar SHA-256
        if not isinstance(expected_hash, str) or not re.fullmatch(
            r"[a-fA-F0-9]{64}",
            expected_hash
        ):
            raise UpdateError(
                "SHA-256 ausente ou inválido. Download cancelado."
            )

        # Validar tamanho informado pelo GitHub
        try:
            expected_size = int(expected_size)
        except (TypeError, ValueError):
            raise UpdateError("Tamanho do instalador inválido.")

        if expected_size <= 0:
            raise UpdateError("Tamanho do instalador inválido.")

        request = urllib.request.Request(
            url,
            headers={"User-Agent": USER_AGENT}
        )

        digest = hashlib.sha256()
        destination = None

        try:
            # Criar arquivo temporário exclusivo
            file_descriptor, temporary_path = tempfile.mkstemp(
                prefix="apostolicsync_update_",
                suffix=".exe"
            )

            import os
            destination = Path(temporary_path)

            with os.fdopen(file_descriptor, "wb") as file:
                downloaded_size = 0

                with urllib.request.urlopen(
                    request,
                    timeout=30
                ) as response:

                    while True:
                        chunk = response.read(1024 * 1024)

                        if not chunk:
                            break

                        downloaded_size += len(chunk)

                        if downloaded_size > expected_size:
                            raise UpdateError(
                                "O arquivo excedeu o tamanho esperado."
                            )

                        digest.update(chunk)
                        file.write(chunk)

            if downloaded_size != expected_size:
                raise UpdateError(
                    "O tamanho do instalador não corresponde ao publicado."
                )

            if digest.hexdigest().lower() != expected_hash.lower():
                raise UpdateError(
                    "SHA-256 não corresponde. Download descartado."
                )

            return destination

        except Exception:
            if destination is not None:
                destination.unlink(missing_ok=True)
            raise

    @staticmethod
    def install_update(installer_path):
        installer = Path(installer_path)

        if not installer.is_file():
            raise UpdateError(
                "Instalador não encontrado."
            )

        if sys.platform != "win32":
            raise UpdateError(
                "A instalação automática só está disponível no Windows."
            )

        subprocess.Popen(
            [str(installer)],
            shell=False
        )
