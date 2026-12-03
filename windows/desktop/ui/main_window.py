
import re
import json
from pathlib import Path

from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QDesktopServices, QColor
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QFrame,
    QLabel,
    QPushButton,
    QStackedWidget,
    QFileDialog,
)

from .sidebar import Sidebar
from .dashboard import DashboardPage
from .theme import app_font, build_stylesheet
from .history import HistoryPage
from .settings import SettingsPage
from .dialogs import AppDialog

from ..services.settings import AppSettings
from ..services.app_info import (
    APP_NAME,
    APP_VERSION,
    DEVELOPER,
    DOWNLOADS_URL,
)
from ..services.connection import ServerConnection
from ..services.websocket_client import WebSocketClient

from . import history as history_module


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.pending_export_service_id = None
        self.pending_history_txt_paths = []
        self.history_loaded = False

        self.api_connected = False
        self.websocket_connected = False
        self.display_connected = False

        self.store = AppSettings()
        self.accent = self.store.get_accent()

        self.export_index_path = (
            Path(__file__).resolve().parents[2]
            / "data"
            / "exported_files.json"
        )

        self.export_index_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        self.exported_files = self.load_export_index()

        self.setWindowTitle("ApostolicSync")
        self.resize(1200, 760)
        self.setMinimumSize(900, 600)

        central = QWidget()
        central.setStyleSheet("background-color: #000000;")
        self.setCentralWidget(central)

        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.sidebar = Sidebar()
        root.addWidget(self.sidebar)

        content = QWidget()
        content.setStyleSheet("background-color: #000000;")

        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(32, 26, 32, 26)
        content_layout.setSpacing(19)

        header = QHBoxLayout()

        self.breadcrumb = QLabel("INÍCIO")
        self.breadcrumb.setFont(app_font(9, weight=700))
        self.breadcrumb.setStyleSheet("""
            color: #888888;
            background: transparent;
            letter-spacing: 1px;
        """)

        header.addWidget(self.breadcrumb)
        header.addStretch()

        self.connection_status = QLabel(
            "●  Conectando ao servidor..."
        )
        self.connection_status.setFont(app_font(9))
        self.connection_status.setStyleSheet("""
            color: #888888;
            background: transparent;
        """)

        header.addWidget(self.connection_status)

        self.update_button = QPushButton("Verificar atualizações")
        self.update_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update_button.setFont(app_font(9, weight=600))
        self.update_button.setStyleSheet("""
            QPushButton {
                color: #FFFFFF;
                background: #191919;
                border: 1px solid #383838;
                border-radius: 6px;
                padding: 7px 12px;
            }
            QPushButton:hover {
                background: #292929;
                border-color: #80C878;
            }
        """)

        header.addWidget(self.update_button)

        self.about_button = QPushButton("Sobre")
        self.about_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.about_button.setFont(app_font(9, weight=600))
        self.about_button.setStyleSheet("""
            QPushButton {
                color: #FFFFFF;
                background: #191919;
                border: 1px solid #383838;
                border-radius: 6px;
                padding: 7px 12px;
            }
            QPushButton:hover {
                background: #292929;
                border-color: #80C878;
            }
        """)

        self.about_button.clicked.connect(self.show_about)
        header.addWidget(self.about_button)
        content_layout.addLayout(header)

        separator = QFrame()
        separator.setFixedHeight(1)
        separator.setStyleSheet("""
            background-color: #222222;
            border: none;
        """)

        content_layout.addWidget(separator)

        self.pages = QStackedWidget()
        self.pages.setStyleSheet("""
            QStackedWidget {
                background-color: #000000;
                border: none;
            }
        """)

        self.dashboard = DashboardPage()
        self.history_page = HistoryPage()
        self.settings_page = SettingsPage()

        self.page_widgets = {
            "dashboard": self.dashboard,
            "history": self.history_page,
            "settings": self.settings_page,
        }

        for page in self.page_widgets.values():
            self.pages.addWidget(page)

        content_layout.addWidget(self.pages)
        root.addWidget(content, 1)

        # SERVIDOR E WEBSOCKET

        self.server = ServerConnection(self)

        self.websocket = WebSocketClient(
            port=self.store.get_port(),
            parent=self
        )

        self.websocket.song_received.connect(
            self.on_song_received
        )

        self.websocket.connection_changed.connect(
            self.on_websocket_connection_changed
        )

        self.server.connection_changed.connect(
            self.on_connection_changed
        )

        self.server.service_changed.connect(
            self.on_service_changed
        )

        self.server.operation_succeeded.connect(
            self.on_operation_succeeded
        )

        self.server.error_occurred.connect(
            self.on_server_error
        )

        # EVENTOS DA INTERFACE

        self.sidebar.page_changed.connect(
            self.change_page
        )

        self.settings_page.accent_changed.connect(
            self.apply_accent
        )

        self.settings_page.export_files_deleted.connect(
            self.remove_exported_files
        )

        self.settings_page.clear_history_requested.connect(
            self.request_clear_history
        )

        self.dashboard.start_service_requested.connect(
            self.start_service
        )

        self.dashboard.stop_service_requested.connect(
            self.stop_service
        )

        self.dashboard.service_name_changed.connect(
            self.rename_active_service
        )

        self.history_page.service_selected.connect(
            self.load_history_songs
        )

        self.history_page.open_export_requested.connect(
            self.open_export_location
        )

        self.history_page.delete_export_requested.connect(
            self.delete_export_file
        )

        self.apply_accent(self.accent)

        self.websocket.start()
        self.server.check_connection()

    # ==================================================
    # STATUS DA CONEXÃO
    # ==================================================

    def on_connection_changed(self, connected, message):
        self.api_connected = connected
        self.update_connection_indicator(message)

    def on_websocket_connection_changed(self, connected, message):
        self.websocket_connected = connected
        self.update_connection_indicator(message)

    def update_connection_indicator(self, message=""):

        connected = (
            self.api_connected
            and self.websocket_connected
        )

        self.dashboard.set_connection_status(
            connected,
            message
        )

        if connected:
            self.connection_status.setText(
                "●  Servidor conectado"
            )

            self.connection_status.setStyleSheet("""
                color: #80C878;
                background: transparent;
            """)

            self.statusBar().showMessage(
                "Conexão com o servidor estabelecida."
            )

            if not self.display_connected:
                self.history_loaded = False
                self.load_history()
                self.history_loaded = True

        else:
            self.connection_status.setText(
                "●  Reconectando..."
            )

            self.connection_status.setStyleSheet("""
                color: #E5A84B;
                background: transparent;
            """)

            self.statusBar().showMessage(
                "Conexão interrompida. Tentando reconectar..."
            )

            self.history_loaded = False

        self.display_connected = connected

    def on_server_error(self, action, error):

        messages = {
            "check": "Não foi possível conectar ao servidor.",
            "active": "Não foi possível consultar o culto ativo.",
            "open": "Não foi possível iniciar o culto.",
            "close": "Não foi possível encerrar o culto.",
            "export_songs": (
                "Não foi possível buscar as músicas para exportação."
            ),
            "history_services": (
                "Não foi possível carregar o histórico de cultos."
            ),
            "history_songs": (
                "Não foi possível carregar as músicas deste culto."
            ),
            "rename_service": (
                "Não foi possível atualizar o nome do culto."
            ),
            "clear_history": (
                "Não foi possível limpar o histórico."
            ),
        }

        if action == "clear_history":
            self.pending_history_txt_paths = []
            self.settings_page.delete_logs_button.setEnabled(
                not self.dashboard.service_active
            )
            self.settings_page.logs_status.setText(
                "A limpeza não foi concluída."
            )

        if action in ("check", "active"):
            self.statusBar().showMessage(
                f"Erro de comunicação: {error}"
            )
            return

        if action in ("export_songs", "close"):
            self.cancel_pending_export()

        if action == "rename_service":
            self.dashboard.save_name_button.setEnabled(True)

        AppDialog.show(
            self,
            "Erro de comunicação",
            (
                f"{messages.get(action, 'Erro no servidor')}\n\n"
                f"Detalhes: {error}"
            ),
            self.accent,
            danger=True
        )

        if action in ("open", "close", "rename_service"):
            self.server.get_active_service()

    # ==================================================
    # CONTROLE DO CULTO
    # ==================================================

    def start_service(self):
        if self.pending_export_service_id is not None:
            return

        if not self.server.connected:
            AppDialog.show(
                self,
                "Servidor desconectado",
                "Não há conexão com o servidor.",
                self.accent
            )
            return

        self.dashboard.start_button.setEnabled(False)
        self.server.open_service()

    def rename_active_service(self, name):
        if not self.dashboard.service_active:
            return

        service_id = self.dashboard.service_id

        if not service_id:
            return

        name = name.strip()

        if not name:
            AppDialog.show(
                self,
                "Nome inválido",
                "Informe um nome para o culto.",
                self.accent
            )
            return

        self.dashboard.save_name_button.setEnabled(False)

        self.server.update_service_name(
            service_id,
            name
        )

    def stop_service(self):
        if self.pending_export_service_id is not None:
            return

        if not self.server.connected:
            AppDialog.show(
                self,
                "Servidor desconectado",
                "Não há conexão com o servidor.",
                self.accent
            )
            return

        service_id = self.dashboard.service_id

        if not service_id:
            AppDialog.show(
                self,
                "Nenhum culto ativo",
                "Não foi encontrado um culto em andamento.",
                self.accent
            )
            return

        confirmed = AppDialog.confirm(
            self,
            "Encerrar culto",
            (
                f"Deseja realmente encerrar "
                f"'{self.dashboard.service_name}'?\n\n"
                "Antes do encerramento, será possível salvar "
                "o registro das músicas em um arquivo TXT."
            ),
            self.accent,
            danger=True
        )

        if not confirmed:
            return

        self.pending_export_service_id = service_id
        self.dashboard.update_controls()

        self.server.get_service_songs(
            service_id,
            purpose="export"
        )

    # ==================================================
    # EXPORTAÇÃO DO CULTO
    # ==================================================

    @staticmethod
    def sanitize_filename(name):
        name = str(name or "").strip()
        name = re.sub(r'[<>:"/\\|?*\x00-\x1F]', "", name)
        name = name.rstrip(". ")

        if not name:
            name = "Culto"

        return name[:100]

    def export_service_songs(self, data):
        service_id = self.pending_export_service_id

        if service_id is None:
            return

        if isinstance(data, list):
            songs = data
        elif isinstance(data, dict):
            songs = data.get(
                "songs",
                data.get("items", [])
            )
        else:
            songs = []

        if not isinstance(songs, list):
            songs = []

        songs = [
            song for song in songs
            if isinstance(song, dict)
        ]

        songs.sort(
            key=lambda song: song.get("id", 0)
        )

        windows_dir = Path(__file__).resolve().parents[2]
        logs_dir = windows_dir / "logs"

        saved_directory = self.store.get_export_directory()

        if saved_directory:
            export_directory = Path(saved_directory).expanduser()
        else:
            export_directory = logs_dir

        try:
            export_directory.mkdir(
                parents=True,
                exist_ok=True
            )
        except OSError as error:
            AppDialog.show(
                self,
                "Erro na pasta de exportação",
                f"Não foi possível acessar a pasta selecionada.\n\n{error}",
                self.accent,
                danger=True
            )
            self.cancel_pending_export()
            return

        service_name = (
            self.dashboard.name_input.text().strip()
            or self.dashboard.service_name
            or "Culto"
        )

        safe_name = self.sanitize_filename(service_name)
        default_filename = f"{safe_name}.txt"

        dialog = QFileDialog(
            self,
            "Salvar registro do culto",
            str(export_directory)
        )

        dialog.setAcceptMode(
            QFileDialog.AcceptMode.AcceptSave
        )

        dialog.setFileMode(
            QFileDialog.FileMode.AnyFile
        )

        dialog.setNameFilter(
            "Arquivo de texto (*.txt)"
        )

        dialog.setDefaultSuffix("txt")
        dialog.setDirectory(str(export_directory))
        dialog.selectFile(default_filename)

        dialog.setOption(
            QFileDialog.Option.DontUseNativeDialog,
            True
        )

        dialog.setStyleSheet("""
            QFileDialog {
                background-color: #090909;
                color: #FFFFFF;
            }
            QLabel {
                color: #FFFFFF;
            }
            QLineEdit {
                color: #FFFFFF;
                background: #111111;
                border: 1px solid #303030;
                border-radius: 5px;
                padding: 5px;
            }
            QPushButton {
                color: #FFFFFF;
                background: #191919;
                border: 1px solid #383838;
                border-radius: 6px;
                padding: 6px 12px;
            }
            QPushButton:hover {
                background: #292929;
            }
            QTreeView, QListView {
                color: #FFFFFF;
                background: #090909;
                border: 1px solid #303030;
            }
        """)

        if not dialog.exec():
            self.cancel_pending_export()
            return

        selected_files = dialog.selectedFiles()

        if not selected_files:
            self.cancel_pending_export()
            return

        filename = selected_files[0]

        if not filename.lower().endswith(".txt"):
            filename += ".txt"

        try:
            lines = [
                "APOSTOLICSYNC",
                "REGISTRO DO CULTO",
                "=" * 45,
                "",
                f"Culto: {service_name}",
                f"Identificação: #{service_id}",
                "",
            ]

            if not songs:
                lines.append(
                    "Nenhuma música foi registrada neste culto."
                )
            else:
                for index, song in enumerate(songs, start=1):
                    title = str(
                        song.get("title") or "Sem título"
                    ).strip()

                    singer = str(
                        song.get("singer") or "Não informado"
                    ).strip()

                    second_title = str(
                        song.get("second_title") or ""
                    ).strip()

                    is_medley = bool(
                        song.get("is_medley", False)
                    )

                    lines.append(f"{index:02d}. {title}")

                    if is_medley and second_title:
                        lines.append(
                            f"    Segunda música: {second_title}"
                        )
                        lines.append("    Tipo: Medley")

                    lines.append(
                        f"    Autor/Intérprete: {singer}"
                    )

                    sent_at = song.get("sent_at")

                    if sent_at:
                        lines.append(
                            f"    Horário: {sent_at}"
                        )

                    lines.append("")

            lines.extend([
                "=" * 45,
                "Exportado pelo ApostolicSync.",
            ])

            with open(
                filename,
                "w",
                encoding="utf-8"
            ) as file:
                file.write("\n".join(lines))

            resolved_filename = str(
                Path(filename).resolve()
            )

            self.store.set_export_directory(
                str(Path(resolved_filename).parent)
            )

            self.exported_files[str(service_id)] = resolved_filename
            self.save_export_index()

        except Exception as error:
            AppDialog.show(
                self,
                "Erro ao salvar",
                (
                    "Não foi possível salvar o arquivo TXT.\n\n"
                    f"Detalhes: {error}\n\n"
                    "O culto continua aberto."
                ),
                self.accent,
                danger=True
            )

            self.cancel_pending_export()
            return

        self.settings_page.update_logs_directory()

        AppDialog.show(
            self,
            "Arquivo salvo",
            (
                "O registro do culto foi salvo com sucesso.\n\n"
                f"Arquivo: {Path(filename).name}\n"
                f"Pasta: {Path(filename).parent}"
            ),
            self.accent
        )

        self.server.close_service(service_id)

    def cancel_pending_export(self):
        self.pending_export_service_id = None
        self.dashboard.update_controls()

    # ==================================================
    # HISTÓRICO
    # ==================================================

    def load_history(self):
        if self.server.connected:
            self.server.get_services()

    def load_history_songs(self, service_id):
        self.server.get_service_songs(
            service_id,
            purpose="history"
        )

    # ==================================================
    # WEBSOCKET
    # ==================================================

    def on_song_received(self, song):
        if not self.dashboard.service_active:
            return

        received_service_id = song.get("service_id")

        if received_service_id != self.dashboard.service_id:
            return

        self.dashboard.add_song(song)

    # ==================================================
    # ATUALIZAÇÃO DO ESTADO DO CULTO
    # ==================================================

    def on_service_changed(self, active, service_id, service):
        self.dashboard.set_service_status(
            active,
            service_id,
            service
        )

        self.settings_page.set_service_active(active)

    def on_operation_succeeded(self, action, data):

        if action == "open":
            AppDialog.show(
                self,
                "Culto iniciado",
                "O culto foi iniciado com sucesso.",
                self.accent
            )
            self.load_history()

        elif action == "rename_service":
            self.dashboard.save_name_button.setEnabled(True)

            name = data.get(
                "name",
                self.dashboard.name_input.text()
            )

            self.dashboard.set_service_name(name)

            AppDialog.show(
                self,
                "Nome atualizado",
                f"O culto agora se chama '{name}'.",
                self.accent
            )
            self.load_history()

        elif action == "export_songs":
            self.export_service_songs(data)

        elif action == "close":
            self.pending_export_service_id = None
            self.dashboard.update_controls()

            AppDialog.show(
                self,
                "Culto encerrado",
                "O culto foi encerrado com sucesso.",
                self.accent
            )
            self.load_history()

        elif action == "clear_history":
            deleted_services = int(
                data.get("deleted_services", 0)
            )
            deleted_songs = int(
                data.get("deleted_songs", 0)
            )

            deleted_txt = 0
            txt_errors = []

            for filename in self.pending_history_txt_paths:
                path = Path(filename)

                try:
                    if path.is_file():
                        path.unlink()
                        deleted_txt += 1
                except OSError as error:
                    txt_errors.append(
                        f"{path.name}: {error}"
                    )

            self.pending_history_txt_paths = []

            self.exported_files.clear()
            self.save_export_index()

            self.dashboard.clear_songs()
            self.history_page.set_services([])

            self.settings_page.delete_logs_button.setEnabled(
                not self.dashboard.service_active
            )

            self.settings_page.logs_status.setText(
                f"Histórico limpo. {deleted_txt} arquivo(s) TXT apagado(s)."
            )

            self.load_history()
            self.server.get_active_service()

            message = (
                f"{deleted_services} culto(s) removido(s).\n"
                f"{deleted_songs} música(s) removida(s).\n"
                f"{deleted_txt} arquivo(s) TXT apagado(s)."
            )

            if txt_errors:
                message += (
                    "\n\nAlguns TXT não puderam ser apagados:\n"
                    + "\n".join(txt_errors[:5])
                )

            AppDialog.show(
                self,
                "Histórico limpo",
                message,
                self.accent,
                danger=bool(txt_errors)
            )

        elif action == "history_services":
            services = data or []
            visible_services = []
            index_changed = False

            for service in services:
                service_id = str(service.get("id"))
                export_path = self.exported_files.get(service_id)

                if not export_path:
                    continue

                path = Path(export_path)

                if not path.is_file():
                    self.exported_files.pop(service_id, None)
                    index_changed = True
                    continue

                service["export_path"] = str(path.resolve())
                visible_services.append(service)

            if index_changed:
                self.save_export_index()

            self.history_page.set_services(visible_services)

    # ==================================================
    # APARÊNCIA
    # ==================================================

    def apply_accent(self, accent):
        color = QColor(accent)

        if not color.isValid():
            return

        self.accent = color.name().upper()

        application = QApplication.instance()

        if application:
            application.setStyleSheet(
                build_stylesheet(self.accent)
            )

        history_module.DEFAULT_ACCENT = self.accent

        self.sidebar.set_accent(self.accent)
        self.dashboard.set_accent(self.accent)
        self.history_page.set_accent(self.accent)

        old_colors = {
            "#80C878": self.accent,
            "#263426": color.darker(450).name().upper(),
            "#395239": color.darker(350).name().upper(),
            "#101810": color.darker(650).name().upper(),
            "#111811": color.darker(650).name().upper(),
            "#142014": color.darker(600).name().upper(),
            "#294429": color.darker(350).name().upper(),
        }

        for page in self.page_widgets.values():
            widgets = [page] + page.findChildren(QWidget)

            for widget in widgets:
                stylesheet = widget.styleSheet()

                if not stylesheet:
                    continue

                updated = stylesheet

                for old_color, new_color in old_colors.items():
                    updated = updated.replace(
                        old_color,
                        new_color
                    )

                if updated != stylesheet:
                    widget.setStyleSheet(updated)

        self.settings_page.accent = self.accent
        self.settings_page.update_color_selection()
        self.settings_page.update_preview()

    # ==================================================
    # NAVEGAÇÃO
    # ==================================================

    def change_page(self, page_id):
        if page_id not in self.page_widgets:
            return

        self.pages.setCurrentWidget(
            self.page_widgets[page_id]
        )

        names = {
            "dashboard": "INÍCIO",
            "history": "HISTÓRICO",
            "settings": "CONFIGURAÇÕES",
        }

        self.breadcrumb.setText(names[page_id])

        if page_id == "history":
            self.load_history()

    # ==================================================
    # GERENCIAMENTO DOS ARQUIVOS EXPORTADOS
    # ==================================================

    def load_export_index(self):
        try:
            if not self.export_index_path.exists():
                return {}

            with open(
                self.export_index_path,
                "r",
                encoding="utf-8"
            ) as file:
                data = json.load(file)

            return data if isinstance(data, dict) else {}

        except (OSError, json.JSONDecodeError):
            return {}

    def save_export_index(self):
        try:
            with open(
                self.export_index_path,
                "w",
                encoding="utf-8"
            ) as file:
                json.dump(
                    self.exported_files,
                    file,
                    ensure_ascii=False,
                    indent=4
                )
        except OSError as error:
            AppDialog.show(
                self,
                "Erro ao salvar registros",
                (
                    "Não foi possível atualizar o índice dos arquivos.\n\n"
                    f"{error}"
                ),
                self.accent,
                danger=True
            )

    def request_clear_history(self, txt_paths):
        if not self.server.connected:
            self.settings_page.delete_logs_button.setEnabled(True)
            AppDialog.show(
                self,
                "Servidor desconectado",
                "Conecte-se ao servidor antes de limpar o histórico.",
                self.accent,
                danger=True
            )
            return

        if self.dashboard.service_active:
            self.settings_page.delete_logs_button.setEnabled(False)
            AppDialog.show(
                self,
                "Culto em andamento",
                "Encerre o culto antes de limpar o histórico.",
                self.accent,
                danger=True
            )
            return

        self.pending_history_txt_paths = list(txt_paths)
        self.settings_page.delete_logs_button.setEnabled(False)
        self.server.clear_history()

    def remove_exported_files(self, deleted_paths):
        deleted = {
            str(Path(filename).resolve())
            for filename in deleted_paths
        }

        changed = False

        for service_id, filename in list(
            self.exported_files.items()
        ):
            try:
                registered_path = str(
                    Path(filename).resolve()
                )
            except (OSError, ValueError):
                continue

            if registered_path in deleted:
                self.exported_files.pop(service_id, None)
                changed = True

        if changed:
            self.save_export_index()

        self.load_history()

    def open_export_location(self, filename):
        path = Path(filename)

        if not path.is_file():
            AppDialog.show(
                self,
                "Arquivo não encontrado",
                "O arquivo TXT não existe mais no local registrado.",
                self.accent,
                danger=True
            )
            return

        QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(path.parent.resolve()))
        )

    def delete_export_file(self, service_id, filename):
        path = Path(filename)

        registered = self.exported_files.get(str(service_id))

        if not registered:
            AppDialog.show(
                self,
                "Registro não encontrado",
                "Esse arquivo não está registrado no índice de exportações.",
                self.accent,
                danger=True
            )
            return

        if Path(registered).resolve() != path.resolve():
            AppDialog.show(
                self,
                "Arquivo não correspondente",
                "O arquivo selecionado não corresponde ao registro deste culto.",
                self.accent,
                danger=True
            )
            return

        if not path.is_file():
            self.exported_files.pop(str(service_id), None)
            self.save_export_index()

            AppDialog.show(
                self,
                "Arquivo não encontrado",
                "O arquivo não existe mais. O índice foi atualizado.",
                self.accent,
                danger=True
            )
            self.load_history()
            return

        confirmed = AppDialog.confirm(
            self,
            "Apagar registro",
            (
                "Deseja realmente apagar este arquivo TXT?\n\n"
                f"{path}\n\n"
                "O culto e suas músicas continuarão no histórico."
            ),
            self.accent,
            danger=True
        )

        if not confirmed:
            return

        try:
            path.unlink()

            self.exported_files.pop(str(service_id), None)
            self.save_export_index()

            selected = self.history_page.selected_service

            if (
                selected
                and str(selected.get("id")) == str(service_id)
            ):
                self.history_page.update_export_file(None)

            AppDialog.show(
                self,
                "Arquivo apagado",
                "O arquivo TXT foi apagado. O histórico do culto foi preservado.",
                self.accent
            )

            self.load_history()

        except OSError as error:
            AppDialog.show(
                self,
                "Erro ao apagar",
                f"Não foi possível apagar o arquivo.\n\n{error}",
                self.accent,
                danger=True
            )

    # ==================================================
    # FECHAMENTO DA JANELA
    # ==================================================

    def show_about(self):
        message = (
            f"{APP_NAME}\\n"
            f"Versão {APP_VERSION}\\n\\n"
            f"Desenvolvido por {DEVELOPER}.\\n\\n"
            "Aplicativo de organização e sincronização "
            "de letras e músicas.\\n\\n"
            "O portal de downloads será aberto no navegador."
        )

        confirmed = AppDialog.confirm(
            self,
            "Sobre o ApostolicSync",
            message + "\\n\\nDeseja acessar o portal de downloads?",
            self.accent
        )

        if confirmed:
            QDesktopServices.openUrl(QUrl(DOWNLOADS_URL))

    def closeEvent(self, event):
        if hasattr(self, "websocket"):
            self.websocket.stop()

        event.accept()
