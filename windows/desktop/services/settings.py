
from PySide6.QtCore import QSettings

from ..ui.theme import DEFAULT_ACCENT, normalize_accent


class AppSettings:
    def __init__(self):
        self.settings = QSettings(
            "Igreja Apostolica do Brasil",
            "ApostolicSync"
        )

    def get_accent(self):
        value = self.settings.value(
            "appearance/accent",
            DEFAULT_ACCENT
        )
        return normalize_accent(value)

    def set_accent(self, color):
        self.settings.setValue(
            "appearance/accent",
            normalize_accent(color)
        )
        self.settings.sync()

    def get_port(self):
        try:
            port = int(
                self.settings.value("connection/port", 8000)
            )
            return max(1, min(65535, port))
        except (TypeError, ValueError):
            return 8000

    def set_port(self, port):
        port = max(1, min(65535, int(port)))
        self.settings.setValue("connection/port", port)
        self.settings.sync()

    def get_auto_update_check(self):
        return self.settings.value(
            "updates/automatic_check",
            True,
            type=bool
        )

    def set_auto_update_check(self, enabled):
        self.settings.setValue(
            "updates/automatic_check",
            bool(enabled)
        )
        self.settings.sync()

    def get_export_directory(self):
        return str(
            self.settings.value("export/directory", "")
        )

    def set_export_directory(self, directory):
        self.settings.setValue(
            "export/directory",
            str(directory)
        )
        self.settings.sync()
