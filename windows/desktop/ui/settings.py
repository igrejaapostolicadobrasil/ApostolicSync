from pathlib import Path
from windows.app_paths import get_logs_directory
import socket

from PySide6.QtCore import Qt, Signal, QUrl
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QGridLayout, QApplication, QLineEdit, QFileDialog, QScrollArea,
    QSizePolicy, QCheckBox,
)

from .theme import BACKGROUND, SURFACE, BORDER, TEXT, MUTED, app_font, normalize_accent
from .dialogs import AppDialog
from ..services.settings import AppSettings

ACCENT_COLORS = ["#80C878", "#55A6F0", "#B38AE8", "#E59A55", "#E87979", "#E5C85B"]


def detect_local_ip():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return "127.0.0.1"
    finally:
        sock.close()


class SettingsPage(QWidget):
    accent_changed = Signal(str)
    server_url_changed = Signal(str)
    export_files_deleted = Signal(list)
    clear_history_requested = Signal(list)
    server_action_requested = Signal(str)

    def __init__(self):
        super().__init__()
        self.store = AppSettings()
        self.accent = self.store.get_accent()
        self.local_ip = detect_local_ip()
        self.color_buttons = []
        self.service_active = False
        self.server_status = "running"
        self.build_ui()
        self.update_color_selection()
        self.update_preview()
        self.update_server_url()
        self.update_logs_directory()
        self.set_server_status("running", "Servidor iniciado com o ApostolicSync.")

    def style_card(self, card):
        card.setObjectName("Card")
        card.setStyleSheet(f"QFrame#Card {{ background-color: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; }}")

    def style_button(self, button, primary=False, danger=False):
        button.setMinimumHeight(42)
        button.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        if primary:
            button.setStyleSheet(f"""QPushButton {{ color:#000; background:{self.accent}; border:1px solid {self.accent}; border-radius:8px; padding:9px 18px; font-weight:700; }} QPushButton:hover {{ background:{QColor(self.accent).lighter(112).name()}; border:1px solid #FFF; }} QPushButton:pressed {{ color:{TEXT}; background:#191919; border:1px solid {self.accent}; }} QPushButton:disabled {{ color:#777; background:#222; border:1px solid #333; }}""")
        elif danger:
            button.setStyleSheet("""QPushButton { color:#FF9292; background:#211010; border:1px solid #633333; border-radius:8px; padding:9px 14px; font-weight:600; } QPushButton:hover { color:#FFF; background:#472020; border:1px solid #E87979; } QPushButton:pressed { background:#160909; } QPushButton:disabled { color:#777; background:#222; border:1px solid #333; }""")
        else:
            button.setStyleSheet(f"""QPushButton {{ color:#FFF; background:#191919; border:1px solid {BORDER}; border-radius:8px; padding:9px 14px; font-weight:600; }} QPushButton:hover {{ background:#292929; border:1px solid {self.accent}; }} QPushButton:pressed {{ background:#090909; }} QPushButton:disabled {{ color:#777; background:#222; border:1px solid #333; }}""")

    def make_label(self, text, size=9, bold=False, color=None):
        label = QLabel(text)
        label.setFont(app_font(size, 700 if bold else 400))
        label.setWordWrap(True)
        label.setStyleSheet(f"color:{color or TEXT}; background:transparent;")
        return label

    def make_card_layout(self, title, description=None):
        card = QFrame()
        self.style_card(card)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 19, 20, 20)
        layout.setSpacing(13)
        layout.addWidget(self.make_label(title, 13, True))
        if description:
            layout.addWidget(self.make_label(description, 9, False, MUTED))
        return card, layout

    def build_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(12)
        main_layout.addWidget(self.make_label("Configurações", 24, True))
        main_layout.addWidget(self.make_label("Personalize o funcionamento do ApostolicSync.", 9, False, MUTED))

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("QScrollArea { background:transparent; border:none; } QScrollArea > QWidget > QWidget { background:transparent; }")
        self.scroll_content = QWidget()
        self.scroll_content.setStyleSheet("background:transparent;")
        self.content_layout = QVBoxLayout(self.scroll_content)
        self.content_layout.setContentsMargins(2, 2, 8, 10)
        self.content_layout.setSpacing(16)

        self.build_updates_section()
        self.build_appearance_section()
        self.build_connection_section()
        self.build_server_control_section()
        self.build_logs_section()
        self.content_layout.addStretch()
        self.scroll.setWidget(self.scroll_content)
        main_layout.addWidget(self.scroll, 1)

        footer = QFrame()
        footer.setStyleSheet("QFrame { background:#090909; border:1px solid #252525; border-radius:10px; }")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(12, 10, 12, 10)
        footer_layout.addWidget(self.make_label("As alterações de aparência são salvas automaticamente.", 8, False, MUTED), 1)
        self.save_button = QPushButton("Salvar configurações")
        self.style_button(self.save_button, primary=True)
        self.save_button.setMinimumWidth(190)
        self.save_button.clicked.connect(self.save_settings)
        footer_layout.addWidget(self.save_button)
        main_layout.addWidget(footer)

    def build_updates_section(self):
        card, layout = self.make_card_layout(
            "Atualizações",
            "Configure como o ApostolicSync verifica novas versões."
        )

        self.auto_update_checkbox = QCheckBox(
            "Buscar atualizações automaticamente ao iniciar"
        )
        self.auto_update_checkbox.setChecked(
            self.store.get_auto_update_check()
        )
        self.auto_update_checkbox.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.auto_update_checkbox.setStyleSheet(
            f"QCheckBox {{ color:{TEXT}; spacing:10px; }}"
            f"QCheckBox::indicator {{ width:18px; height:18px; }}"
        )
        self.auto_update_checkbox.toggled.connect(
            self.store.set_auto_update_check
        )

        layout.addWidget(self.auto_update_checkbox)
        layout.addWidget(
            self.make_label(
                "A busca manual continua disponível no botão de atualizações do cabeçalho.",
                9,
                False,
                MUTED
            )
        )

        self.content_layout.addWidget(card)

    def build_appearance_section(self):
        card, layout = self.make_card_layout("Aparência", "Escolha uma cor predefinida ou informe uma cor personalizada.")
        self.color_grid = QGridLayout()
        self.color_grid.setHorizontalSpacing(12)
        self.color_grid.setVerticalSpacing(12)
        for index, color in enumerate(ACCENT_COLORS):
            button = QPushButton()
            button.setFixedSize(42, 42)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setToolTip(color)
            button.clicked.connect(lambda checked=False, selected=color: self.select_accent(selected))
            self.color_buttons.append((button, color))
            self.color_grid.addWidget(button, index // 6, index % 6)
        layout.addLayout(self.color_grid)
        layout.addWidget(self.make_label("COR PERSONALIZADA", 8, True, MUTED))
        custom_row = QHBoxLayout()
        custom_row.setSpacing(10)
        self.color_preview = QFrame()
        self.color_preview.setFixedSize(42, 42)
        self.color_input = QLineEdit(self.accent)
        self.color_input.setPlaceholderText("#80C878")
        self.color_input.setMinimumWidth(120)
        self.color_input.setMaximumWidth(180)
        self.color_input.setMinimumHeight(42)
        self.color_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.apply_color_button = QPushButton("Aplicar cor")
        self.apply_color_button.setMinimumWidth(125)
        self.style_button(self.apply_color_button)
        self.apply_color_button.clicked.connect(self.apply_custom_color)
        custom_row.addWidget(self.color_preview)
        custom_row.addWidget(self.color_input, 1)
        custom_row.addWidget(self.apply_color_button)
        custom_row.addStretch(1)
        layout.addLayout(custom_row)
        self.content_layout.addWidget(card)

    def select_accent(self, color):
        self.accent = normalize_accent(color)
        self.color_input.setText(self.accent)
        self.store.set_accent(self.accent)
        self.update_color_selection()
        self.update_preview()
        self.update_button_styles()
        self.accent_changed.emit(self.accent)

    def apply_custom_color(self):
        color = QColor(self.color_input.text().strip())
        if not color.isValid():
            self.color_input.setText(self.accent)
            AppDialog.show(self, "Cor inválida", "Informe uma cor hexadecimal válida, por exemplo #80C878.", self.accent, danger=True)
            return
        self.select_accent(color.name().upper())

    def update_color_selection(self):
        for button, color in self.color_buttons:
            selected = color == self.accent
            border = "#FFFFFF" if selected else "#333333"
            width = 3 if selected else 1
            button.setStyleSheet(f"QPushButton {{ background:{color}; border:{width}px solid {border}; border-radius:21px; padding:0; }} QPushButton:hover {{ border:3px solid #FFFFFF; }}")

    def update_preview(self):
        self.color_preview.setStyleSheet(f"QFrame {{ background:{self.accent}; border:1px solid #555; border-radius:8px; }}")

    def update_button_styles(self):
        self.style_button(self.save_button, primary=True)
        self.style_button(self.apply_color_button)
        self.style_button(self.choose_logs_button)
        self.style_button(self.open_logs_button)
        self.style_button(self.delete_logs_button, danger=True)
        self.style_button(self.copy_button)
        self.style_button(self.server_toggle_button, primary=(self.server_status == "stopped"), danger=(self.server_status == "running"))
        self.style_button(self.server_restart_button)

    def build_connection_section(self):
        card, layout = self.make_card_layout("Conexão", "Endereço utilizado pelos dispositivos Android na mesma rede local.")
        layout.addWidget(self.make_label("ENDEREÇO DO SERVIDOR", 8, True, MUTED))
        address_row = QHBoxLayout()
        address_row.setSpacing(10)
        self.address_display = QLineEdit()
        self.address_display.setReadOnly(True)
        self.address_display.setMinimumHeight(42)
        self.address_display.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.copy_button = QPushButton("Copiar endereço")
        self.copy_button.setMinimumWidth(145)
        self.style_button(self.copy_button)
        self.copy_button.clicked.connect(self.copy_server_url)
        address_row.addWidget(self.address_display, 1)
        address_row.addWidget(self.copy_button)
        layout.addLayout(address_row)
        self.network_status = self.make_label("O notebook e os dispositivos precisam estar conectados à mesma rede Wi-Fi.", 9, False, MUTED)
        layout.addWidget(self.network_status)
        self.content_layout.addWidget(card)

    def build_server_control_section(self):
        card, layout = self.make_card_layout("Controle do servidor", "Gerencie a comunicação entre o notebook e os dispositivos Android.")
        self.server_status_label = self.make_label("Servidor em execução.", 9, False, MUTED)
        layout.addWidget(self.server_status_label)
        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        self.server_toggle_button = QPushButton("Desligar servidor")
        self.server_restart_button = QPushButton("Reiniciar servidor")
        self.style_button(self.server_toggle_button, danger=True)
        self.style_button(self.server_restart_button)
        self.server_toggle_button.clicked.connect(lambda: self.server_action_requested.emit("toggle"))
        self.server_restart_button.clicked.connect(lambda: self.server_action_requested.emit("restart"))
        buttons.addWidget(self.server_toggle_button, 1)
        buttons.addWidget(self.server_restart_button, 1)
        layout.addLayout(buttons)
        self.content_layout.addWidget(card)

    def set_server_status(self, status, message=""):
        self.server_status = status
        labels = {
            "running": ("Servidor em execução.", "#80C878"),
            "stopped": ("Servidor desligado.", "#E87979"),
            "starting": ("Iniciando servidor...", "#E5A84B"),
            "stopping": ("Desligando servidor...", "#E5A84B"),
            "restarting": ("Reiniciando servidor...", "#E5A84B"),
        }
        default_text, color = labels.get(status, ("Estado do servidor desconhecido.", MUTED))
        self.server_status_label.setText(message or default_text)
        self.server_status_label.setStyleSheet(f"color:{color}; background:transparent;")
        busy = status in ("starting", "stopping", "restarting")
        self.server_toggle_button.setEnabled(not busy)
        self.server_restart_button.setEnabled(not busy and status == "running")
        if status == "running":
            self.server_toggle_button.setText("Desligar servidor")
            self.style_button(self.server_toggle_button, danger=True)
        elif status == "stopped":
            self.server_toggle_button.setText("Ligar servidor")
            self.style_button(self.server_toggle_button, primary=True)
        else:
            self.server_toggle_button.setText("Aguarde...")
        self.style_button(self.server_restart_button)

    def update_server_url(self, value=None):
        url = f"http://{self.local_ip}:{self.store.get_port()}"
        self.address_display.setText(url)
        self.server_url_changed.emit(url)

    def copy_server_url(self):
        QApplication.clipboard().setText(self.address_display.text())
        self.network_status.setText("Endereço copiado para a área de transferência.")
        self.network_status.setStyleSheet(f"color:{self.accent}; background:transparent;")

    def refresh_local_ip(self):
        self.local_ip = detect_local_ip()
        self.update_server_url()

    def set_service_active(self, active):
        self.service_active = bool(active)
    
        if hasattr(self, "delete_logs_button"):
            self.delete_logs_button.setEnabled(
                not self.service_active
            )

    def build_logs_section(self):
        card, layout = self.make_card_layout("Registros e arquivos", "Gerencie os TXT e limpe todo o histórico armazenado.")
        layout.addWidget(self.make_label("PASTA DE EXPORTAÇÃO", 8, True, MUTED))
        self.logs_directory_label = QLineEdit()
        self.logs_directory_label.setReadOnly(True)
        self.logs_directory_label.setMinimumHeight(42)
        layout.addWidget(self.logs_directory_label)
        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        self.choose_logs_button = QPushButton("Escolher pasta")
        self.open_logs_button = QPushButton("Abrir pasta")
        self.delete_logs_button = QPushButton("Limpar histórico e TXT")
        for button in (self.choose_logs_button, self.open_logs_button, self.delete_logs_button):
            button.setMinimumWidth(110)
        self.style_button(self.choose_logs_button)
        self.style_button(self.open_logs_button)
        self.style_button(self.delete_logs_button, danger=True)
        self.choose_logs_button.clicked.connect(self.choose_logs_directory)
        self.open_logs_button.clicked.connect(self.open_logs_directory)
        self.delete_logs_button.clicked.connect(self.delete_logs)
        buttons.addWidget(self.choose_logs_button)
        buttons.addWidget(self.open_logs_button)
        buttons.addWidget(self.delete_logs_button)
        layout.addLayout(buttons)
        self.logs_status = self.make_label("Os arquivos TXT serão gerenciados nesta pasta.", 9, False, MUTED)
        layout.addWidget(self.logs_status)
        self.content_layout.addWidget(card)

    def get_logs_directory(self):
        saved_directory = self.store.get_export_directory().strip()
        if saved_directory:
            return Path(saved_directory).expanduser()
        return get_logs_directory()

    def update_logs_directory(self):
        directory = self.get_logs_directory()
        self.logs_directory_label.setText(str(directory))
        self.logs_directory_label.setToolTip(str(directory))

    def choose_logs_directory(self):
        current_directory = self.get_logs_directory()
        selected_directory = QFileDialog.getExistingDirectory(self, "Escolher pasta dos registros", str(current_directory))
        if not selected_directory:
            return
        try:
            directory = Path(selected_directory)
            directory.mkdir(parents=True, exist_ok=True)
            self.store.set_export_directory(str(directory.resolve()))
            self.update_logs_directory()
            self.logs_status.setText("Pasta de exportação atualizada com sucesso.")
            self.logs_status.setStyleSheet(f"color:{self.accent}; background:transparent;")
        except OSError as error:
            AppDialog.show(self, "Erro ao selecionar pasta", f"Não foi possível utilizar essa pasta.\n\n{error}", self.accent, danger=True)

    def open_logs_directory(self):
        directory = self.get_logs_directory()
        try:
            directory.mkdir(parents=True, exist_ok=True)
            opened = QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory.resolve())))
            if not opened:
                raise OSError("O Windows não conseguiu abrir a pasta.")
        except OSError as error:
            AppDialog.show(self, "Erro ao abrir pasta", f"Não foi possível abrir a pasta.\n\n{error}", self.accent, danger=True)

    def delete_logs(self):
        if self.service_active:
            AppDialog.show(
                self,
                "Culto em andamento",
                "Encerre o culto antes de limpar o histórico.",
                self.accent,
                danger=True
            )
            return
    
        directory = self.get_logs_directory()
    
        try:
            files = []
    
            if directory.exists():
                files = [
                    file for file in directory.iterdir()
                    if file.is_file()
                    and file.suffix.lower() == ".txt"
                ]
    
            message = (
                "Esta operação apagará permanentemente:\n\n"
                "• Todos os cultos armazenados no banco de dados\n"
                "• Todas as músicas do histórico\n"
                f"• {len(files)} arquivo(s) TXT encontrado(s)\n\n"
                "Os IDs dos cultos e das músicas serão reiniciados.\n"
                "Essa ação não poderá ser desfeita.\n\n"
                "Deseja continuar?"
            )
    
            confirmed = AppDialog.confirm(
                self,
                "Limpar todo o histórico",
                message,
                self.accent,
                danger=True
            )
    
            if not confirmed:
                return
    
            paths = [str(file.resolve()) for file in files]
    
            self.delete_logs_button.setEnabled(False)
            self.logs_status.setText(
                "Aguardando confirmação do servidor..."
            )
    
            self.clear_history_requested.emit(paths)
    
        except OSError as error:
            AppDialog.show(
                self,
                "Erro ao acessar registros",
                f"Não foi possível verificar os arquivos TXT.\n\n{error}",
                self.accent,
                danger=True
            )

    def save_settings(self):
        self.store.set_accent(self.accent)
        self.update_server_url()
        self.update_logs_directory()
        self.network_status.setText("Configurações salvas com sucesso.")
        self.network_status.setStyleSheet(f"color:{self.accent}; background:transparent;")
