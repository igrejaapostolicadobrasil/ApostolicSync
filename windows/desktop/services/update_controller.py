
from PySide6.QtCore import QObject, QThread, Signal

from .updater import UpdateManager
from ..ui.dialogs import AppDialog


class UpdateCheckWorker(QThread):
    completed = Signal(object, str)

    def __init__(self, manager, parent=None):
        super().__init__(parent)
        self.manager = manager

    def run(self):
        try:
            update = self.manager.check_for_update()
            self.completed.emit(update, "")
        except Exception as error:
            self.completed.emit(None, str(error))


class UpdateDownloadWorker(QThread):
    completed = Signal(str, str)

    def __init__(self, manager, update, parent=None):
        super().__init__(parent)
        self.manager = manager
        self.update = update

    def run(self):
        try:
            path = self.manager.download_update(self.update)
            self.completed.emit(str(path), "")
        except Exception as error:
            self.completed.emit("", str(error))


class UpdateController(QObject):

    def __init__(self, window, parent=None):
        super().__init__(parent)

        self.window = window
        self.manager = UpdateManager()

        self.check_worker = None
        self.download_worker = None

        # Verificação manual pelo cabeçalho
        self.window.update_button.clicked.connect(
            self.check_for_updates
        )

        # Verificação automática ao iniciar
        self.check_for_updates()

    def check_for_updates(self):

        if (
            self.check_worker is not None
            and self.check_worker.isRunning()
        ):
            return

        if (
            self.download_worker is not None
            and self.download_worker.isRunning()
        ):
            return

        self.window.update_button.setEnabled(False)
        self.window.statusBar().showMessage(
            "Verificando atualizações..."
        )

        worker = UpdateCheckWorker(
            self.manager,
            self
        )

        self.check_worker = worker

        worker.completed.connect(
            self.on_check_completed
        )

        worker.finished.connect(
            self.on_check_finished
        )

        worker.start()

    def on_check_finished(self):
        self.check_worker = None
        self.window.update_button.setEnabled(True)

    def on_check_completed(self, update, error):

        if error:
            self.window.statusBar().showMessage(
                "Não foi possível verificar atualizações.",
                6000
            )

            AppDialog.show(
                self.window,
                "Erro ao verificar atualizações",
                error,
                self.window.accent,
                danger=True
            )
            return

        if not update:
            self.window.statusBar().showMessage(
                "O ApostolicSync já está atualizado.",
                5000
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
            "Deseja baixar esta atualização?"
        )

        confirmed = AppDialog.confirm(
            self.window,
            "Atualização disponível",
            message,
            self.window.accent
        )

        if confirmed:
            self.download_update(update)

    def download_update(self, update):

        if (
            self.download_worker is not None
            and self.download_worker.isRunning()
        ):
            return

        self.window.update_button.setEnabled(False)

        self.window.statusBar().showMessage(
            "Baixando atualização..."
        )

        worker = UpdateDownloadWorker(
            self.manager,
            update,
            self
        )

        self.download_worker = worker

        worker.completed.connect(
            lambda path, error, data=update:
                self.on_download_completed(path, error, data)
        )

        worker.finished.connect(
            self.on_download_finished
        )

        worker.start()

    def on_download_finished(self):
        self.download_worker = None
        self.window.update_button.setEnabled(True)

    def on_download_completed(self, path, error, update):

        if error:
            AppDialog.show(
                self.window,
                "Falha no download",
                (
                    "Não foi possível baixar ou verificar "
                    "o instalador.\n\n"
                    f"Detalhes: {error}"
                ),
                self.window.accent,
                danger=True
            )

            self.window.statusBar().showMessage(
                "Falha ao baixar atualização.",
                6000
            )
            return

        confirmed = AppDialog.confirm(
            self.window,
            "Instalador verificado",
            (
                f"A atualização {update['version']} foi baixada "
                "e teve sua integridade verificada.\n\n"
                f"Arquivo: {path}\n\n"
                "Deseja abrir o instalador agora?\n\n"
                "O Windows poderá solicitar permissões. "
                "O aplicativo não realizará a instalação "
                "silenciosamente."
            ),
            self.window.accent
        )

        if not confirmed:
            self.window.statusBar().showMessage(
                f"Instalador salvo em: {path}",
                10000
            )
            return

        try:
            self.manager.install_update(path)

            self.window.statusBar().showMessage(
                "Instalador iniciado. Siga as instruções do Windows.",
                10000
            )

        except Exception as install_error:
            AppDialog.show(
                self.window,
                "Erro ao abrir instalador",
                str(install_error),
                self.window.accent,
                danger=True
            )

    def shutdown(self):
        for worker in (
            self.check_worker,
            self.download_worker
        ):
            if worker is not None and worker.isRunning():
                worker.wait()