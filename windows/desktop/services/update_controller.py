from PySide6.QtCore import QObject, QThread, Signal, QUrl
from PySide6.QtGui import QDesktopServices

from .updater import UpdateManager
from .settings import AppSettings
from .app_info import DOWNLOADS_URL
from ..ui.dialogs import AppDialog


class UpdateCheckWorker(QThread):
    completed = Signal(object, str, bool)

    def __init__(self, manager, manual, parent=None):
        super().__init__(parent)
        self.manager = manager
        self.manual = manual

    def run(self):
        try:
            update = self.manager.check_for_update()
            self.completed.emit(update, "", self.manual)
        except Exception as error:
            self.completed.emit(None, str(error), self.manual)


class UpdateController(QObject):

    def __init__(self, window, parent=None):
        super().__init__(parent)

        self.window = window
        self.manager = UpdateManager()
        self.settings = AppSettings()
        self.check_worker = None

        self.window.update_button.clicked.connect(self.check_for_updates)

        if self.settings.get_auto_update_check():
            self.check_for_updates(manual=False)

    def check_for_updates(self, manual=True):

        if self.check_worker is not None and self.check_worker.isRunning():
            return

        self.window.update_button.setEnabled(False)
        self.window.statusBar().showMessage("Verificando atualizações...")

        worker = UpdateCheckWorker(self.manager, manual, self)
        self.check_worker = worker

        worker.completed.connect(self.on_check_completed)
        worker.finished.connect(self.on_check_finished)
        worker.start()

    def on_check_finished(self):
        self.check_worker = None
        self.window.update_button.setEnabled(True)

    def on_check_completed(self, update, error, manual):

        if error:
            self.window.statusBar().showMessage(
                "Não foi possível verificar atualizações.",
                6000
            )

            if manual:
                AppDialog.show(
                    self.window,
                    "Erro ao verificar atualizações",
                    error,
                    self.window.accent,
                    danger=True
                )
            return

        if not update:
            if manual:
                self.window.statusBar().showMessage(
                    "O ApostolicSync já está atualizado.",
                    5000
                )
            else:
                self.window.statusBar().showMessage(
                    "Atualizações verificadas.",
                    4000
                )
            return

        notes = update.get("notes", "").strip()
        if not notes:
            notes = "Não foram informadas novidades."

        if len(notes) > 1500:
            notes = notes[:1500] + "\n\n..."

        message = (
            "Uma nova versão do ApostolicSync está disponível.\n\n"
            f"Versão instalada: {self.manager.current_version}\n"
            f"Nova versão: {update['version']}\n\n"
            f"Novidades:\n{notes}\n\n"
            "Deseja abrir o site para baixar a atualização?"
        )

        confirmed = AppDialog.confirm(
            self.window,
            "Atualização disponível",
            message,
            self.window.accent
        )

        if confirmed:
            opened = QDesktopServices.openUrl(QUrl(DOWNLOADS_URL))
            if opened:
                self.window.statusBar().showMessage(
                    "Site de downloads aberto.",
                    6000
                )
            else:
                AppDialog.show(
                    self.window,
                    "Não foi possível abrir o site",
                    f"Acesse manualmente:\n{DOWNLOADS_URL}",
                    self.window.accent,
                    danger=True
                )

    def shutdown(self):
        worker = self.check_worker
        if worker is not None and worker.isRunning():
            worker.wait()
