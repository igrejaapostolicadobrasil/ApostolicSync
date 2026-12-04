import sys
import time
import threading
import ctypes
from pathlib import Path

from PySide6.QtCore import (
    QObject,
    QThread,
    Signal,
    QLockFile,
    QTimer,
    QPropertyAnimation,
    QEasingCurve,
    Qt,
)
from PySide6.QtWidgets import (
    QApplication,
    QMessageBox,
    QWidget,
    QLabel,
    QVBoxLayout,
    QGraphicsOpacityEffect,
)
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QRadialGradient

from .ui.main_window import MainWindow
from .ui.theme import build_stylesheet, DEFAULT_ACCENT
from .ui.dialogs import AppDialog
from .services.settings import AppSettings
from .services.update_controller import UpdateController


class StartupSplash(QWidget):
    finished = Signal()

    def __init__(self, logo_path, accent):
        super().__init__(
            None,
            Qt.WindowType.SplashScreen
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint,
        )
        self._accent = QColor(accent)
        self._opacity = QGraphicsOpacityEffect(self)
        self._opacity.setOpacity(1.0)
        self.setGraphicsEffect(self._opacity)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        logo = QLabel(self)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet("background: transparent; border: none;")
        pixmap = QPixmap(str(logo_path))
        if not pixmap.isNull():
            logo.setPixmap(
                pixmap.scaled(
                    148,
                    148,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        layout.addWidget(logo)

        self._static_timer = QTimer(self)
        self._static_timer.setSingleShot(True)
        self._static_timer.setInterval(1500)
        self._static_timer.timeout.connect(self._begin_transition)

        self._fade_animation = QPropertyAnimation(self._opacity, b"opacity", self)
        self._fade_animation.setDuration(500)
        self._fade_animation.setStartValue(1.0)
        self._fade_animation.setEndValue(0.0)
        self._fade_animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._fade_animation.finished.connect(self._finish)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#000000"))

        if not self._accent.isValid():
            return

        radius = max(220.0, min(self.width(), self.height()) * 0.42)
        for center in (
            (0.0, 0.0),
            (float(self.width()), float(self.height())),
        ):
            gradient = QRadialGradient(center[0], center[1], radius)
            for position, alpha in ((0.0, 24), (0.45, 11), (1.0, 0)):
                color = QColor(self._accent)
                color.setAlpha(alpha)
                gradient.setColorAt(position, color)
            painter.fillRect(self.rect(), gradient)

    def start(self):
        self.showFullScreen()
        self._static_timer.start()

    def _begin_transition(self):
        self._fade_animation.start()

    def _finish(self):
        self.finished.emit()
        self.close()


class ServerOperationWorker(QThread):
    completed = Signal(str, bool, str)

    def __init__(self, operation, start_callback, stop_callback, parent=None):
        super().__init__(parent)
        self.operation = operation
        self.start_callback = start_callback
        self.stop_callback = stop_callback

    def run(self):
        try:
            if self.operation == "start":
                success, message = self.start_callback()
                self.completed.emit("running" if success else "stopped", success, message)
                return

            if self.operation == "stop":
                success = self.stop_callback()
                message = "Servidor desligado." if success else "Não foi possível encerrar o servidor dentro do tempo esperado."
                self.completed.emit("stopped" if success else "running", success, message)
                return

            stopped = self.stop_callback()
            if not stopped:
                self.completed.emit("running", False, "Não foi possível encerrar o servidor; a reinicialização foi cancelada.")
                return

            success, message = self.start_callback()
            self.completed.emit("running" if success else "stopped", success, "Servidor reiniciado com sucesso." if success else message)
        except Exception as error:
            self.completed.emit("stopped", False, f"Falha ao controlar o servidor: {error}")


class ServerController(QObject):
    status_changed = Signal(str, str)
    operation_finished = Signal(bool, str)

    def __init__(self, start_callback, stop_callback, parent=None):
        super().__init__(parent)
        self.start_callback = start_callback
        self.stop_callback = stop_callback
        self.status = "running"
        self.worker = None

    def _begin(self, operation):
        if self.worker is not None and self.worker.isRunning():
            return
        transitional = {"start": "starting", "stop": "stopping", "restart": "restarting"}[operation]
        messages = {
            "starting": "Iniciando servidor...",
            "stopping": "Desligando servidor...",
            "restarting": "Reiniciando servidor...",
        }
        self.status = transitional
        self.status_changed.emit(transitional, messages[transitional])
        worker = ServerOperationWorker(operation, self.start_callback, self.stop_callback, self)
        self.worker = worker
        worker.completed.connect(self._on_completed)
        worker.finished.connect(lambda current=worker: self._on_worker_finished(current))
        worker.start()

    def _on_completed(self, status, success, message):
        self.status = status
        self.status_changed.emit(status, message)
        self.operation_finished.emit(success, message)

    def _on_worker_finished(self, worker):
        if self.worker is worker:
            self.worker = None
        worker.deleteLater()

    def start(self):
        if self.status == "stopped":
            self._begin("start")

    def stop(self):
        if self.status == "running":
            self._begin("stop")

    def restart(self):
        if self.status == "running":
            self._begin("restart")

    def shutdown(self):
        worker = self.worker

        if worker is not None and worker.isRunning():
            worker.wait(45000)

            # Nunca encerrar o servidor enquanto a thread ainda opera.
            if worker.isRunning():
                worker.wait()

        try:
            return self.stop_callback()
        except Exception:
            return False


def handle_server_action(action, controller, window):
    if action == "toggle":
        if controller.status == "running":
            confirmed = AppDialog.confirm(
                window,
                "Desligar servidor",
                "Os dispositivos Android perderão a conexão e não poderão enviar músicas até o servidor ser ligado novamente. Deseja continuar?",
                window.accent,
                danger=True,
            )
            if confirmed:
                controller.stop()
        elif controller.status == "stopped":
            controller.start()
        return

    if action == "restart":
        confirmed = AppDialog.confirm(
            window,
            "Reiniciar servidor",
            "A comunicação com os dispositivos será interrompida brevemente. Os dados e os registros dos cultos serão preservados. Deseja reiniciar?",
            window.accent,
            danger=True,
        )
        if confirmed:
            controller.restart()


def handle_server_result(success, message, window, controller):
    window.statusBar().showMessage(message, 8000)
    if not success:
        AppDialog.show(
            window,
            "Não foi possível concluir a operação",
            message,
            window.accent,
            danger=True,
        )


def main():
    if sys.platform == "win32":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "IgrejaApostolicaDoBrasil.ApostolicSync.Desktop"
        )

    app = QApplication(sys.argv)
    app.setApplicationName("ApostolicSync")
    app.setOrganizationName("Igreja Apostólica do Brasil")

    if getattr(sys, "frozen", False):
        resource_root = Path(sys._MEIPASS)
    else:
        resource_root = Path(__file__).resolve().parents[2]

    icon_path = resource_root / "branding" / "apostolicsync.ico"
    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))

    lock_directory = Path.home() / "AppData" / "Local" / "ApostolicSync"
    try:
        lock_directory.mkdir(parents=True, exist_ok=True)
        instance_lock = QLockFile(str(lock_directory / "app.lock"))

        if not instance_lock.tryLock(1000):
            QMessageBox.information(
                None,
                "ApostolicSync já está aberto",
                "Já existe uma instância do ApostolicSync em execução."
            )
            return 0

    except OSError as error:
        QMessageBox.critical(
            None,
            "Erro de inicialização",
            f"Não foi possível proteger a execução do aplicativo:\n{error}"
        )
        return 1

    app.setStyleSheet(build_stylesheet(DEFAULT_ACCENT))

    settings = AppSettings()
    server_dir = Path(__file__).resolve().parents[1] / "server"
    if not server_dir.exists():
        QMessageBox.critical(None, "Erro", f"Pasta do servidor não encontrada:\n{server_dir}")
        return 1

    server_path = str(server_dir)
    if server_path not in sys.path:
        sys.path.insert(0, server_path)

    try:
        import uvicorn
    except ImportError:
        QMessageBox.critical(None, "Erro ao iniciar servidor", "Uvicorn não instalado.\n\nExecute:\npython -m pip install fastapi \"uvicorn[standard]\"")
        return 1

    server_state = {"server": None, "thread": None, "error": None}

    def start_server():
        try:
            port = int(settings.get_port())
        except (TypeError, ValueError):
            return False, "A porta configurada é inválida."

        if not 1 <= port <= 65535:
            return False, "A porta deve estar entre 1 e 65535."

        current_thread = server_state["thread"]
        current_server = server_state["server"]

        if current_thread is not None and current_thread.is_alive():
            if current_server is not None and current_server.started:
                return True, f"Servidor já está funcionando na porta {port}."

            return False, (
                "A instância anterior do servidor ainda está encerrando. "
                "Aguarde alguns segundos antes de tentar novamente."
            )

        server_state["server"] = None
        server_state["thread"] = None
        server_state["error"] = None

        try:
            config = uvicorn.Config(
                "main:app",
                host="0.0.0.0",
                port=port,
                log_level="info",
                log_config=None
            )
            server = uvicorn.Server(config)

            def run():
                try:
                    server.run()
                except Exception as error:
                    server_state["error"] = error

            thread = threading.Thread(
                target=run,
                daemon=True,
                name="ApostolicSyncServer"
            )

            server_state["server"] = server
            server_state["thread"] = thread
            thread.start()

        except Exception as error:
            server_state["server"] = None
            server_state["thread"] = None
            return False, f"Falha ao preparar o servidor: {error}"

        timeout = time.monotonic() + 12

        while time.monotonic() < timeout:
            if server.started:
                return True, f"Servidor funcionando na porta {port}."

            if not thread.is_alive():
                error = server_state["error"]

                server_state["server"] = None
                server_state["thread"] = None

                return False, (
                    f"Falha ao iniciar o servidor: {error}"
                    if error
                    else "O servidor encerrou antes de concluir a inicialização."
                )

            time.sleep(0.05)

        server.should_exit = True
        thread.join(timeout=8)

        if not thread.is_alive():
            server_state["server"] = None
            server_state["thread"] = None
            return False, (
                f"O servidor excedeu o tempo de inicialização na porta {port}. "
                "O processo foi encerrado."
            )

        return False, (
            f"O servidor não iniciou na porta {port} dentro do tempo esperado "
            "e ainda está encerrando. Aguarde antes de tentar novamente."
        )

    def stop_server():
        server = server_state["server"]
        thread = server_state["thread"]
        if server is not None:
            server.should_exit = True
        if thread is not None and thread.is_alive():
            thread.join(timeout=12)
        stopped = thread is None or not thread.is_alive()
        if stopped:
            server_state["server"] = None
            server_state["thread"] = None
        return stopped

    controller = ServerController(start_server, stop_server)
    controller.status = "starting"

    window = MainWindow()
    window.settings_page.server_action_requested.connect(
        lambda action: handle_server_action(action, controller, window)
    )
    controller.status_changed.connect(window.settings_page.set_server_status)
    controller.operation_finished.connect(
        lambda success, text: handle_server_result(success, text, window, controller)
    )
    window.settings_page.set_server_status("starting", "Iniciando servidor...")

    splash = StartupSplash(
        resource_root / "branding" / "rounded-apostolicsync-icon.png",
        settings.get_accent(),
    )
    startup_result = {"completed": False, "success": None, "message": ""}

    def handle_initial_server_result(status, success, message):
        startup_result.update(
            completed=True,
            success=success,
            message=message,
        )
        controller.status = status
        controller.status_changed.emit(status, message)

        if not success and window.isVisible():
            handle_server_result(success, message, window, controller)

    def show_main_window():
        window.show()
        update_controller = UpdateController(window, app)
        app.aboutToQuit.connect(update_controller.shutdown)

        if startup_result["completed"] and not startup_result["success"]:
            handle_server_result(
                False,
                startup_result["message"],
                window,
                controller,
            )

    startup_worker = ServerOperationWorker(
        "start",
        start_server,
        stop_server,
        controller,
    )
    controller.worker = startup_worker
    startup_worker.completed.connect(handle_initial_server_result)
    startup_worker.finished.connect(
        lambda current=startup_worker: controller._on_worker_finished(current)
    )

    splash.finished.connect(show_main_window)
    app.aboutToQuit.connect(controller.shutdown)
    splash.start()
    app.processEvents()
    startup_worker.start()

    return app.exec()

if __name__ == "__main__":
    sys.exit(main())



