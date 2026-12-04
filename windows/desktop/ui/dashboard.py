
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QGridLayout, QFrame, QLabel, QPushButton,
    QLineEdit, QScrollArea
)

from .components import Card, PageTitle, SectionTitle, clean_singer
from .theme import app_font, DEFAULT_ACCENT, BORDER


class InfoCard(Card):
    def __init__(self, title, value, description, parent=None):
        super().__init__(parent, padding=19)

        self.setMinimumHeight(125)

        self.title_label = QLabel(title)
        self.title_label.setStyleSheet("""
            color: #888888;
            background: transparent;
            font-size: 9pt;
        """)

        self.value_label = QLabel(value)
        self.value_label.setFont(app_font(19, weight=700))
        self.value_label.setStyleSheet("""
            color: #FFFFFF;
            background: transparent;
        """)

        self.description_label = QLabel(description)
        self.description_label.setWordWrap(True)
        self.description_label.setStyleSheet("""
            color: #777777;
            background: transparent;
            font-size: 8pt;
        """)

        self.layout.addWidget(self.title_label)
        self.layout.addWidget(self.value_label)
        self.layout.addWidget(self.description_label)
        self.layout.addStretch()

    def set_value(self, value, color="#FFFFFF"):
        self.value_label.setText(value)
        self.value_label.setStyleSheet(
            f"color:{color}; background:transparent;"
        )

    def set_description(self, description):
        self.description_label.setText(description)


class DashboardPage(QWidget):
    start_service_requested = Signal()
    stop_service_requested = Signal()
    service_name_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.accent = DEFAULT_ACCENT
        self.service_active = False
        self.connected = False
        self.service_id = None
        self.service_name = "Culto"
        self.name_input_dirty = False
        self.song_total = 0
        self.received_song_ids = set()

        self.setStyleSheet("background-color: transparent;")

        # Área rolável para impedir que os controles sejam cortados.
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        scroll.setStyleSheet("""
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollBar:vertical {
                background: #090909;
                width: 8px;
                margin: 0;
            }
            QScrollBar::handle:vertical {
                background: #383838;
                border-radius: 4px;
                min-height: 25px;
            }
            QScrollBar::handle:vertical:hover {
                background: #555555;
            }
            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {
                height: 0;
            }
        """)

        content = QWidget()
        content.setStyleSheet("background-color: transparent;")

        root = QVBoxLayout(content)
        root.setContentsMargins(0, 0, 8, 0)
        root.setSpacing(18)

        root.addWidget(
            PageTitle(
                "Painel de controle",
                "Acompanhe o culto e as músicas recebidas em tempo real."
            )
        )

        # Indicadores
        indicators = QGridLayout()
        indicators.setSpacing(14)

        self.service_card = InfoCard(
            "ESTADO DO CULTO",
            "Inativo",
            "Nenhum culto aberto"
        )

        self.connection_card = InfoCard(
            "CONEXÃO",
            "Desconectado",
            "Aguardando conexão com o servidor"
        )

        self.songs_card = InfoCard(
            "MÚSICAS RECEBIDAS",
            "0",
            "Nesta sessão"
        )

        indicators.addWidget(self.service_card, 0, 0)
        indicators.addWidget(self.connection_card, 0, 1)
        indicators.addWidget(self.songs_card, 0, 2)

        root.addLayout(indicators)

        # Controle do culto
        service_card = Card(padding=22)

        service_header = QHBoxLayout()
        service_header.addWidget(
            SectionTitle("Controle do culto")
        )
        service_header.addStretch()

        self.service_badge = QLabel("SEM CULTO ATIVO")
        self.service_badge.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        service_header.addWidget(self.service_badge)

        service_card.layout.addLayout(service_header)

        self.service_message = QLabel(
            "Conecte-se ao servidor para controlar o culto."
        )
        self.service_message.setWordWrap(True)
        self.service_message.setStyleSheet("""
            color: #999999;
            background: transparent;
            font-size: 10pt;
        """)

        service_card.layout.addWidget(self.service_message)

        # Nome do culto
        name_layout = QVBoxLayout()
        name_layout.setSpacing(7)

        self.name_label = QLabel("Nome do culto")
        self.name_label.setStyleSheet("""
            color: #AAAAAA;
            background: transparent;
            font-size: 9pt;
        """)

        name_controls = QHBoxLayout()
        name_controls.setSpacing(9)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText(
            "Ex.: Culto de domingo"
        )
        self.name_input.setText("Culto")
        self.name_input.textEdited.connect(self.mark_service_name_dirty)
        self.name_input.setMaxLength(100)
        self.name_input.setMinimumHeight(40)
        self.name_input.setSizePolicy(
            self.name_input.sizePolicy().Policy.Expanding,
            self.name_input.sizePolicy().Policy.Fixed
        )
        self.name_input.setStyleSheet("""
            QLineEdit {
                color: #FFFFFF;
                background: #080808;
                border: 1px solid #303030;
                border-radius: 7px;
                padding: 0 11px;
            }
            QLineEdit:focus {
                border: 1px solid #80C878;
            }
            QLineEdit:disabled {
                color: #777777;
                background: #111111;
            }
        """)

        self.save_name_button = QPushButton("Salvar nome")
        self.save_name_button.setMinimumHeight(40)
        self.save_name_button.setMinimumWidth(115)
        self.save_name_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.save_name_button.clicked.connect(
            self.save_service_name
        )

        name_controls.addWidget(self.name_input, 1)
        name_controls.addWidget(self.save_name_button)

        name_layout.addWidget(self.name_label)
        name_layout.addLayout(name_controls)

        service_card.layout.addLayout(name_layout)

        # Botões em uma linha separada do campo de nome.
        buttons = QHBoxLayout()
        buttons.setSpacing(10)

        self.start_button = QPushButton("Iniciar culto")
        self.start_button.setMinimumHeight(43)
        self.start_button.setMinimumWidth(130)
        self.start_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.start_button.clicked.connect(
            self.start_service_requested.emit
        )

        self.stop_button = QPushButton("Encerrar culto")
        self.stop_button.setMinimumHeight(43)
        self.stop_button.setMinimumWidth(130)
        self.stop_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.stop_button.clicked.connect(
            self.stop_service_requested.emit
        )

        buttons.addWidget(self.start_button, 1)
        buttons.addWidget(self.stop_button, 1)

        service_card.layout.addLayout(buttons)

        root.addWidget(service_card)

        # Músicas recentes
        songs_card = Card(padding=22)

        songs_header = QHBoxLayout()
        songs_header.addWidget(
            SectionTitle("Músicas recentes")
        )
        songs_header.addStretch()

        self.songs_count = QLabel("0 registros")
        self.songs_count.setStyleSheet("""
            color: #777777;
            background: transparent;
            font-size: 9pt;
        """)

        songs_header.addWidget(self.songs_count)
        songs_card.layout.addLayout(songs_header)

        separator = QFrame()
        separator.setFixedHeight(1)
        separator.setStyleSheet(
            f"background-color: {BORDER}; border: none;"
        )
        songs_card.layout.addWidget(separator)

        self.empty_songs = QLabel(
            "Nenhuma música recebida ainda.\n"
            "As músicas enviadas pelo aplicativo Android aparecerão aqui."
        )
        self.empty_songs.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.empty_songs.setMinimumHeight(115)
        self.empty_songs.setWordWrap(True)
        self.empty_songs.setStyleSheet("""
            color: #777777;
            background: transparent;
            font-size: 9pt;
        """)

        songs_card.layout.addWidget(self.empty_songs)

        self.song_list = QVBoxLayout()
        self.song_list.setSpacing(8)
        songs_card.layout.addLayout(self.song_list)

        root.addWidget(songs_card)
        root.addStretch()

        scroll.setWidget(content)
        outer_layout.addWidget(scroll)

        self.set_accent(self.accent)
        self.update_controls()

    def save_service_name(self):
        name = self.name_input.text().strip()

        if name:
            self.service_name_changed.emit(name)

    def mark_service_name_dirty(self, _text):
        self.name_input_dirty = True

    def set_service_name(self, name, force=False):
        self.service_name = name or "Culto"

        if force or not self.name_input_dirty:
            self.name_input.setText(self.service_name)
            self.name_input_dirty = False

    def set_accent(self, color):
        self.accent = color

        self.start_button.setStyleSheet(f"""
            QPushButton {{
                color: #000000;
                background-color: {self.accent};
                border: 1px solid {self.accent};
                border-radius: 7px;
                padding: 10px 18px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background-color: {self.accent};
            }}
            QPushButton:disabled {{
                color: #666666;
                background-color: #202020;
                border: 1px solid #303030;
            }}
        """)

        self.save_name_button.setStyleSheet(f"""
            QPushButton {{
                color: #000000;
                background: {self.accent};
                border: 1px solid {self.accent};
                border-radius: 7px;
                padding: 8px 13px;
                font-weight: 600;
            }}
            QPushButton:disabled {{
                color: #666666;
                background: #202020;
                border: 1px solid #303030;
            }}
        """)

        self.stop_button.setStyleSheet("""
            QPushButton {
                color: #FFFFFF;
                background-color: #191919;
                border: 1px solid #383838;
                border-radius: 7px;
                padding: 10px 18px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #252525;
            }
            QPushButton:disabled {
                color: #666666;
                background-color: #111111;
                border: 1px solid #252525;
            }
        """)

        self.update_service_badge()
        self.update_controls()

    def update_controls(self):
        self.start_button.setEnabled(
            self.connected and not self.service_active
        )

        self.stop_button.setEnabled(
            self.connected and self.service_active
        )

        self.name_input.setEnabled(
            self.connected and self.service_active
        )

        self.save_name_button.setEnabled(
            self.connected and self.service_active
        )

    def update_service_badge(self):
        if self.service_active:
            self.service_badge.setText("CULTO EM ANDAMENTO")
            self.service_badge.setStyleSheet(f"""
                QLabel {{
                    color: {self.accent};
                    background-color: #101810;
                    border: 1px solid {self.accent};
                    border-radius: 7px;
                    padding: 6px 10px;
                    font-size: 8pt;
                    font-weight: 600;
                }}
            """)
        else:
            self.service_badge.setText("SEM CULTO ATIVO")
            self.service_badge.setStyleSheet("""
                QLabel {
                    color: #888888;
                    background-color: #111111;
                    border: 1px solid #252525;
                    border-radius: 7px;
                    padding: 6px 10px;
                    font-size: 8pt;
                    font-weight: 600;
                }
            """)

    def set_connection_status(self, connected, message=None):
        self.connected = connected

        if connected:
            self.connection_card.set_value("Conectado", "#80C878")
            self.connection_card.set_description(
                "Comunicação com o servidor estabelecida"
            )
            self.service_message.setText(
                "Servidor conectado. Você pode controlar o culto."
            )
        else:
            self.connection_card.set_value("Desconectado", "#E87979")
            self.connection_card.set_description(
                message or "Aguardando conexão com o servidor"
            )
            self.service_message.setText(
                "Não foi possível conectar ao servidor. "
                "Verifique a porta configurada."
            )

        self.update_controls()

    def set_service_status(self, active, service_id=None, service=None):
        previous_service_id = self.service_id

        self.service_active = active
        self.service_id = service_id if active else None

        if active:
            if previous_service_id != service_id:
                self.clear_songs()

            if service:
                self.set_service_name(
                    service.get("name") or "Culto"
                )

            self.service_card.set_value("Ativo")
            self.service_card.set_description(
                self.service_name
            )

            if service:
                date = service.get("date", "")
                start_time = service.get("start_time", "")

                self.service_message.setText(
                    f"{self.service_name} — iniciado em "
                    f"{date} às {start_time}."
                )
            else:
                self.service_message.setText(
                    f"{self.service_name} em andamento."
                )
        else:
            self.service_card.set_value("Inativo")
            self.service_card.set_description(
                "Nenhum culto aberto"
            )
            self.service_message.setText(
                "Não há culto ativo. Você pode iniciar um novo culto."
            )
            self.set_service_name("Culto", force=True)

        self.update_service_badge()
        self.update_controls()

    def set_song_count(self, count):
        self.song_total = count
        self.songs_card.set_value(str(count))
        self.songs_card.set_description(
            "Registros nesta sessão"
        )

        self.songs_count.setText(
            f"{count} registro" if count == 1
            else f"{count} registros"
        )

    def add_song(self, song):
        if not isinstance(song, dict):
            return

        song_id = song.get("song_id", song.get("id"))

        if song_id is not None:
            if song_id in self.received_song_ids:
                return

            self.received_song_ids.add(song_id)

        self.empty_songs.hide()

        title = str(
            song.get("title") or "Sem título"
        ).strip()

        singer = clean_singer(song.get("singer"))

        second_title = str(
            song.get("second_title") or ""
        ).strip()

        is_medley = bool(
            song.get("is_medley", False)
        )

        item = QFrame()
        item.setStyleSheet("""
            QFrame {
                background-color: #090909;
                border: 1px solid #242424;
                border-radius: 8px;
            }
        """)

        item_layout = QVBoxLayout(item)
        item_layout.setContentsMargins(13, 10, 13, 10)
        item_layout.setSpacing(4)

        title_label = QLabel(title)
        title_label.setWordWrap(True)
        title_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        title_label.setStyleSheet("""
            color: #FFFFFF;
            background: transparent;
            border: none;
            font-size: 10pt;
            font-weight: 600;
        """)
        item_layout.addWidget(title_label)

        singer_label = QLabel(singer)
        singer_label.setWordWrap(True)
        singer_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        singer_label.setStyleSheet("""
            color: #999999;
            background: transparent;
            border: none;
            font-size: 9pt;
        """)
        item_layout.addWidget(singer_label)

        if is_medley and second_title:
            medley_label = QLabel(
                f"Medley — segunda música: {second_title}"
            )
            medley_label.setWordWrap(True)
            medley_label.setStyleSheet(f"""
                color: {self.accent};
                background: transparent;
                border: none;
                font-size: 9pt;
            """)
            item_layout.addWidget(medley_label)

        sent_at = str(
            song.get("sent_at") or ""
        ).replace("T", " ")

        if sent_at:
            time_label = QLabel(f"Recebida: {sent_at}")
            time_label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            time_label.setStyleSheet("""
                color: #666666;
                background: transparent;
                border: none;
                font-size: 8pt;
            """)
            item_layout.addWidget(time_label)

        self.song_list.insertWidget(0, item)
        self.set_song_count(self.song_total + 1)

    def clear_songs(self):
        while self.song_list.count():
            item = self.song_list.takeAt(0)
            widget = item.widget()

            if widget:
                widget.deleteLater()

        self.received_song_ids.clear()
        self.set_song_count(0)
        self.empty_songs.show()

