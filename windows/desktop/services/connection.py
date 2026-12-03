
import json
import re
import subprocess
import urllib.error
import urllib.request

from PySide6.QtCore import QObject, QThread, Signal, QTimer

from .settings import AppSettings


def is_wifi_connected():
    """
    Verifica se existe uma conexão Wi-Fi ativa no Windows.
    """

    try:
        result = subprocess.run(
            ["netsh", "wlan", "show", "interfaces"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            timeout=3,
            creationflags=getattr(
                subprocess,
                "CREATE_NO_WINDOW",
                0
            )
        )

        if result.returncode != 0:
            return False

        output = result.stdout

        match = re.search(
            r"^\s*(?:State|Estado)\s*:\s*(.+?)\s*$",
            output,
            re.MULTILINE | re.IGNORECASE
        )

        if not match:
            return False

        state = match.group(1).strip().lower()

        return state in ("connected", "conectado")

    except Exception:
        return False


class ApiWorker(QThread):
    response = Signal(str, object, str)

    def __init__(self, action, url, method="GET", payload=None):
        super().__init__()

        self.action = action
        self.url = url
        self.method = method
        self.payload = payload

    def run(self):
        try:
            body = None

            if self.payload is not None:
                body = json.dumps(
                    self.payload,
                    ensure_ascii=False
                ).encode("utf-8")

            request = urllib.request.Request(
                self.url,
                data=body,
                method=self.method,
                headers={"Content-Type": "application/json"}
            )

            with urllib.request.urlopen(request, timeout=5) as result:
                content = result.read().decode("utf-8")
                data = json.loads(content) if content else {}

            self.response.emit(self.action, data, "")

        except urllib.error.HTTPError as error:
            try:
                content = error.read().decode("utf-8")
                data = json.loads(content) if content else {}

                message = data.get("detail", str(error))

                if isinstance(message, dict):
                    message = message.get("message", str(message))

            except Exception:
                message = str(error)

            self.response.emit(self.action, {}, str(message))

        except Exception as error:
            self.response.emit(self.action, {}, str(error))


class ServerConnection(QObject):
    connection_changed = Signal(bool, str)
    service_changed = Signal(bool, int, object)
    operation_succeeded = Signal(str, object)
    error_occurred = Signal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.settings = AppSettings()
        self.workers = []

        self.connected = False
        self.check_in_progress = False
        self.status_known = False

        self.monitor_timer = QTimer(self)
        self.monitor_timer.setInterval(3000)
        self.monitor_timer.timeout.connect(
            self.check_connection
        )
        self.monitor_timer.start()

    def get_base_url(self):
        port = self.settings.get_port()
        return f"http://127.0.0.1:{port}"

    def set_connection_state(self, connected, message):
        changed = (
            not self.status_known
            or self.connected != connected
        )

        self.connected = connected
        self.status_known = True

        if changed:
            self.connection_changed.emit(
                connected,
                message
            )

    def request(self, action, path, method="GET", payload=None):
        url = self.get_base_url() + path

        worker = ApiWorker(
            action,
            url,
            method,
            payload
        )

        self.workers.append(worker)

        worker.response.connect(
            self.handle_response
        )

        worker.finished.connect(
            lambda current=worker: self.remove_worker(current)
        )

        worker.start()

    def remove_worker(self, worker):
        if worker in self.workers:
            self.workers.remove(worker)

        worker.deleteLater()

    def check_connection(self):
        if self.check_in_progress:
            return

        self.check_in_progress = True

        if not is_wifi_connected():
            self.check_in_progress = False

            self.set_connection_state(
                False,
                "Wi-Fi desconectado"
            )
            return

        self.request(
            "check",
            "/services/active"
        )

    def get_active_service(self):
        self.request("active", "/services/active")

    def clear_history(self):
        self.request(
            "clear_history",
            "/services/history/clear",
            "POST",
            {"confirm": True}
        )

    def get_services(self):
        self.request("history_services", "/services")

    def get_service_songs(self, service_id, purpose="export"):
        action = (
            "history_songs"
            if purpose == "history"
            else "export_songs"
        )

        self.request(
            action,
            f"/services/{int(service_id)}/songs"
        )

    def open_service(self):
        self.request(
            "open",
            "/services/open",
            "POST"
        )

    def close_service(self, service_id):
        self.request(
            "close",
            f"/services/{int(service_id)}/close",
            "POST"
        )

    def update_service_name(self, service_id, name):
        self.request(
            "rename_service",
            f"/services/{int(service_id)}/name",
            "PATCH",
            {"name": name}
        )

    def handle_response(self, action, data, error):

        if action == "check":
            self.check_in_progress = False

            if error:
                self.set_connection_state(
                    False,
                    error
                )

                self.error_occurred.emit(
                    action,
                    error
                )
                return

            if not is_wifi_connected():
                self.set_connection_state(
                    False,
                    "Wi-Fi desconectado"
                )
                return

            self.set_connection_state(
                True,
                "Comunicação com o servidor estabelecida"
            )

            active = bool(data.get("active", False))
            service = data.get("service") or {}
            service_id = int(service.get("id", 0) or 0)

            self.service_changed.emit(
                active,
                service_id,
                service
            )
            return

        if error:
            self.error_occurred.emit(
                action,
                error
            )

            if action not in ("active",):
                self.check_connection()

            return

        if action == "active":
            active = bool(data.get("active", False))
            service = data.get("service") or {}
            service_id = int(service.get("id", 0) or 0)

            self.service_changed.emit(
                active,
                service_id,
                service
            )
            return

        if action in (
            "open",
            "close",
            "export_songs",
            "history_services",
            "history_songs",
            "rename_service",
            "clear_history"
        ):
            self.operation_succeeded.emit(
                action,
                data
            )

            if action in ("open", "close", "rename_service", "clear_history"):
                self.get_active_service()
