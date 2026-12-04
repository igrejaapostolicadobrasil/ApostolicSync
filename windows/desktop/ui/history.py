
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QFrame, QScrollArea, QPushButton,
    QSizePolicy
)

from .theme import (
    BACKGROUND, SURFACE, BORDER, TEXT,
    MUTED, DEFAULT_ACCENT, app_font
)
from .components import clean_singer


class HistoryPage(QWidget):
    service_selected = Signal(int)
    open_export_requested = Signal(str)
    open_export_file_requested = Signal(str)
    delete_export_requested = Signal(int, str)

    def __init__(self):
        super().__init__()

        self.services = []
        self.selected_service = None
        self.service_buttons = []
        self.accent = DEFAULT_ACCENT
        self.current_export_path = None
        self.current_export_service_id = None

        self.setStyleSheet("background: transparent;")
        self.build_ui()

    def build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 28)
        root.setSpacing(24)

        header = QHBoxLayout()

        title_area = QVBoxLayout()
        title_area.setSpacing(5)

        title = QLabel("Histórico")
        title.setFont(app_font(26, 700))
        title.setStyleSheet(
            f"color: {TEXT}; background: transparent; border: none;"
        )

        subtitle = QLabel(
            "Consulte os cultos realizados e suas músicas registradas."
        )
        subtitle.setFont(app_font(10))
        subtitle.setStyleSheet(
            f"color: {MUTED}; background: transparent; border: none;"
        )

        title_area.addWidget(title)
        title_area.addWidget(subtitle)

        self.total_label = QLabel("0 CULTOS")
        self.total_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.total_label.setFont(app_font(9, 700))

        header.addLayout(title_area)
        header.addStretch()
        header.addWidget(self.total_label, 0, Qt.AlignmentFlag.AlignTop)

        root.addLayout(header)

        content = QHBoxLayout()
        content.setSpacing(16)

        # Lista de cultos
        self.list_panel = QFrame()
        self.list_panel.setObjectName("historyListPanel")
        self.list_panel.setFixedWidth(310)
        self.list_panel.setStyleSheet(f"""
            QFrame#historyListPanel {{
                background: {SURFACE};
                border: 1px solid {BORDER};
                border-radius: 12px;
            }}
        """)

        list_layout = QVBoxLayout(self.list_panel)
        list_layout.setContentsMargins(16, 17, 16, 16)
        list_layout.setSpacing(13)

        list_header = QHBoxLayout()

        list_title = QLabel("Cultos")
        list_title.setFont(app_font(12, 700))
        list_title.setStyleSheet(
            f"color: {TEXT}; background: transparent; border: none;"
        )

        self.list_count = QLabel("0")

        list_header.addWidget(list_title)
        list_header.addStretch()
        list_header.addWidget(self.list_count)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Buscar culto...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setFixedHeight(39)
        self.search_input.setFont(app_font(10))
        self.search_input.textChanged.connect(self.filter_services)

        self.services_scroll = QScrollArea()
        self.services_scroll.setWidgetResizable(True)
        self.services_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.services_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        self.services_container = QWidget()
        self.services_layout = QVBoxLayout(self.services_container)
        self.services_layout.setContentsMargins(10, 10, 10, 10)
        self.services_layout.setSpacing(7)
        self.services_scroll.setWidget(self.services_container)

        list_layout.addLayout(list_header)
        list_layout.addWidget(self.search_input)
        list_layout.addWidget(self.services_scroll, 1)

        # Detalhes do culto
        self.details_panel = QFrame()
        self.details_panel.setObjectName("historyDetailsPanel")
        self.details_panel.setStyleSheet(f"""
            QFrame#historyDetailsPanel {{
                background: {SURFACE};
                border: 1px solid {BORDER};
                border-radius: 12px;
            }}
        """)

        details_layout = QVBoxLayout(self.details_panel)
        details_layout.setContentsMargins(23, 21, 23, 20)
        details_layout.setSpacing(17)

        self.details_title = QLabel("Selecione um culto")
        self.details_title.setFont(app_font(19, 700))
        self.details_title.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.details_title.setStyleSheet(
            f"color: {TEXT}; background: transparent; border: none;"
        )

        self.details_subtitle = QLabel(
            "As informações do culto aparecerão aqui."
        )
        self.details_subtitle.setFont(app_font(10))
        self.details_subtitle.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.details_subtitle.setStyleSheet(
            f"color: {MUTED}; background: transparent; border: none;"
        )

        separator = QFrame()
        separator.setFixedHeight(1)
        separator.setStyleSheet(
            f"background: {BORDER}; border: none;"
        )

        # Arquivo TXT do culto
        self.export_file_panel = QFrame()
        self.export_file_panel.setStyleSheet(f"""
            QFrame {{
                background: #090909;
                border: 1px solid {BORDER};
                border-radius: 8px;
            }}
        """)

        export_layout = QVBoxLayout(self.export_file_panel)
        export_layout.setContentsMargins(13, 11, 13, 11)
        export_layout.setSpacing(8)

        export_title = QLabel("ARQUIVO DE REGISTRO")
        export_title.setFont(app_font(8, 700))
        export_title.setStyleSheet(
            f"color: {MUTED}; background: transparent; border: none;"
        )

        self.export_path_label = QLabel(
            "Nenhum arquivo TXT associado a este culto."
        )
        self.export_path_label.setFont(app_font(9))
        self.export_path_label.setWordWrap(True)
        self.export_path_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.export_path_label.setStyleSheet(
            "color: #FFFFFF; background: transparent; border: none; font-weight: 600;"
        )
        self.export_path_label.setText("Nenhum arquivo TXT associado a este culto.")

        self.export_directory_label = QLabel("")
        self.export_directory_label.setFont(app_font(8))
        self.export_directory_label.setWordWrap(True)
        self.export_directory_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.export_directory_label.setStyleSheet(
            f"color: {MUTED}; background: transparent; border: none;"
        )

        export_buttons = QHBoxLayout()
        export_buttons.setSpacing(7)

        self.open_export_file_button = QPushButton("Abrir TXT")
        self.open_export_button = QPushButton("Abrir pasta")
        self.delete_export_button = QPushButton("Apagar")

        for button in (
            self.open_export_file_button,
            self.open_export_button,
            self.delete_export_button
        ):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFixedHeight(32)

        self.open_export_file_button.clicked.connect(
            self.request_open_export_file
        )
        self.open_export_button.clicked.connect(
            self.request_open_export
        )

        self.delete_export_button.clicked.connect(
            self.request_delete_export
        )

        export_buttons.addWidget(self.open_export_file_button)
        export_buttons.addWidget(self.open_export_button)
        export_buttons.addWidget(self.delete_export_button)

        export_layout.addWidget(export_title)
        export_layout.addWidget(self.export_path_label)
        export_layout.addWidget(self.export_directory_label)
        export_layout.addLayout(export_buttons)

        # Músicas
        songs_header = QHBoxLayout()

        songs_title = QLabel("Músicas registradas")
        songs_title.setFont(app_font(12, 700))
        songs_title.setStyleSheet(
            f"color: {TEXT}; background: transparent; border: none;"
        )

        self.songs_count = QLabel("0 músicas")
        self.songs_count.setFont(app_font(9))
        self.songs_count.setStyleSheet(
            f"color: {MUTED}; background: transparent; border: none;"
        )

        songs_header.addWidget(songs_title)
        songs_header.addStretch()
        songs_header.addWidget(self.songs_count)

        self.songs_scroll = QScrollArea()
        self.songs_scroll.setWidgetResizable(True)
        self.songs_scroll.setFrameShape(QFrame.Shape.NoFrame)

        self.songs_container = QWidget()
        self.songs_layout = QVBoxLayout(self.songs_container)
        self.songs_layout.setContentsMargins(10, 10, 10, 10)
        self.songs_layout.setSpacing(9)
        self.songs_scroll.setWidget(self.songs_container)

        details_layout.addWidget(self.details_title)
        details_layout.addWidget(self.details_subtitle)
        details_layout.addWidget(self.export_file_panel)
        details_layout.addWidget(separator)
        details_layout.addLayout(songs_header)
        details_layout.addWidget(self.songs_scroll, 1)

        content.addWidget(self.list_panel)
        content.addWidget(self.details_panel, 1)

        root.addLayout(content, 1)

        self.show_empty_services()
        self.show_empty_songs()
        self.update_accent_styles()
        self.update_export_file(None)

    # ==================================================
    # APARÊNCIA
    # ==================================================

    def set_accent(self, accent):
        self.accent = accent
        self.update_accent_styles()
        self.render_services(self.filtered_services())

    def update_accent_styles(self):
        self.total_label.setStyleSheet(f"""
            color: {self.accent};
            background: #101810;
            border: 1px solid {self.accent};
            border-radius: 7px;
            padding: 8px 13px;
        """)

        self.list_count.setStyleSheet(f"""
            color: {self.accent};
            background: transparent;
            border: none;
        """)

        self.search_input.setStyleSheet(f"""
            QLineEdit {{
                background: #080808;
                color: {TEXT};
                border: 1px solid {BORDER};
                border-radius: 10px;
                padding: 0 12px;
            }}
            QLineEdit:focus {{
                border: 1px solid {self.accent};
            }}
        """)

    # ==================================================
    # UTILITÁRIOS
    # ==================================================

    def clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)

            widget = item.widget()
            if widget:
                widget.deleteLater()

            child = item.layout()
            if child:
                self.clear_layout(child)

    def service_name(self, service):
        return (
            service.get("name")
            or service.get("title")
            or "Culto"
        )

    def service_date(self, service):
        date = service.get("date") or "Data não informada"
        start = service.get("start_time") or ""

        if start:
            return f"{date} · {start}"

        return str(date)

    def filtered_services(self):
        query = self.search_input.text().strip().lower()

        if not query:
            return self.services

        return [
            service for service in self.services
            if query in " ".join(
                str(value)
                for value in service.values()
                if value is not None
            ).lower()
        ]

    # ==================================================
    # ARQUIVOS TXT
    # ==================================================

    def update_export_file(self, path):
        self.current_export_path = str(path) if path else None

        if self.selected_service:
            self.current_export_service_id = int(
                self.selected_service["id"]
            )
        else:
            self.current_export_service_id = None

        exists = bool(
            self.current_export_path
            and Path(self.current_export_path).is_file()
        )

        if not self.current_export_path:
            self.export_path_label.setText(
                "Nenhum arquivo TXT associado a este culto."
            )
            self.export_directory_label.clear()
        else:
            path = Path(self.current_export_path)
            self.export_path_label.setText(
                path.name if exists else f"Arquivo não encontrado: {path.name}"
            )
            self.export_directory_label.setText(
                f"Pasta: {path.parent}"
            )
            self.export_path_label.setToolTip(str(path))
            self.export_directory_label.setToolTip(str(path.parent))

        self.open_export_file_button.setEnabled(exists)
        self.open_export_button.setEnabled(exists)
        self.delete_export_button.setEnabled(exists)

        self.open_export_button.setStyleSheet(f"""
            QPushButton {{
                color: #FFFFFF;
                background: #191919;
                border: 1px solid {BORDER};
                border-radius: 6px;
                padding: 5px 10px;
            }}
            QPushButton:disabled {{
                color: #555555;
                background: #101010;
            }}
        """)

        self.open_export_file_button.setStyleSheet(
            self.open_export_button.styleSheet()
        )

        self.delete_export_button.setStyleSheet("""
            QPushButton {
                color: #E87979;
                background: #1B1010;
                border: 1px solid #633333;
                border-radius: 6px;
                padding: 5px 10px;
            }
            QPushButton:disabled {
                color: #555555;
                background: #101010;
                border: 1px solid #252525;
            }
        """)

    def request_open_export(self):
        if self.current_export_path:
            self.open_export_requested.emit(
                self.current_export_path
            )

    def request_open_export_file(self):
        if self.current_export_path:
            self.open_export_file_requested.emit(
                self.current_export_path
            )

    def request_delete_export(self):
        if (
            self.current_export_path
            and self.current_export_service_id is not None
        ):
            self.delete_export_requested.emit(
                self.current_export_service_id,
                self.current_export_path
            )

    # ==================================================
    # LISTA DE CULTOS
    # ==================================================

    def show_empty_services(self):
        self.clear_layout(self.services_layout)

        empty = QLabel("Nenhum culto encontrado")
        empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty.setFont(app_font(10))
        empty.setStyleSheet(
            f"color: {MUTED}; background: transparent; border: none;"
        )

        self.services_layout.addStretch()
        self.services_layout.addWidget(empty)
        self.services_layout.addStretch()

    def set_services(self, services):
        selected_id = (
            self.selected_service.get("id")
            if self.selected_service
            else None
        )

        self.services = services or []
        self.total_label.setText(
            f"{len(self.services)} CULTOS"
        )

        self.selected_service = next(
            (
                service for service in self.services
                if service.get("id") == selected_id
            ),
            None
        )

        self.render_services(self.filtered_services())

        if self.selected_service:
            self.update_export_file(
                self.selected_service.get("export_path")
            )

    def render_services(self, services):
        self.clear_layout(self.services_layout)
        self.service_buttons = []

        self.list_count.setText(str(len(services)))

        if not services:
            self.show_empty_services()
            return

        for service in services:
            name = self.service_name(service)
            date = self.service_date(service)

            button = QPushButton()
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setCheckable(True)
            button.setMinimumHeight(67)
            button.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Fixed
            )

            button.setStyleSheet(f"""
                QPushButton {{
                    text-align: left;
                    background: #090909;
                    border: 1px solid transparent;
                    border-radius: 8px;
                    padding: 9px 12px;
                }}
                QPushButton:hover {{
                    background: #151515;
                    border: 1px solid {BORDER};
                }}
                QPushButton:checked {{
                    background: #111811;
                    border: 1px solid {self.accent};
                }}
            """)

            item_layout = QVBoxLayout(button)
            item_layout.setContentsMargins(0, 0, 0, 0)
            item_layout.setSpacing(5)

            name_label = QLabel(str(name))
            name_label.setFont(app_font(10, 700))
            name_label.setStyleSheet("""
                color: #FFFFFF;
                background: transparent;
                border: none;
            """)

            date_label = QLabel(str(date))
            date_label.setFont(app_font(9))
            date_label.setStyleSheet("""
                color: #888888;
                background: transparent;
                border: none;
            """)

            item_layout.addWidget(name_label)
            item_layout.addWidget(date_label)

            button.clicked.connect(
                lambda checked=False, selected=service:
                self.select_service(selected)
            )

            self.services_layout.addWidget(button)
            self.service_buttons.append((button, service))

        self.services_layout.addStretch()

        if self.selected_service:
            selected_id = self.selected_service.get("id")

            for button, service in self.service_buttons:
                if service.get("id") == selected_id:
                    button.setChecked(True)

    def filter_services(self, text):
        self.render_services(self.filtered_services())

    def select_service(self, service):
        self.selected_service = service

        for button, item in self.service_buttons:
            button.setChecked(
                item.get("id") == service.get("id")
            )

        self.details_title.setText(self.service_name(service))

        status = (
            "Em andamento"
            if service.get("end_time") is None
            else f"Encerrado às {service.get('end_time')}"
        )

        self.details_subtitle.setText(
            f"{self.service_date(service)} · {status}"
        )

        self.update_export_file(
            service.get("export_path")
        )

        self.show_loading_songs()
        self.service_selected.emit(int(service["id"]))

    # ==================================================
    # MÚSICAS
    # ==================================================

    def show_empty_songs(self):
        self.clear_layout(self.songs_layout)

        empty = QLabel(
            "Selecione um culto para visualizar suas músicas."
        )
        empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty.setFont(app_font(10))
        empty.setWordWrap(True)
        empty.setStyleSheet(
            f"color: {MUTED}; background: transparent; border: none;"
        )

        self.songs_layout.addStretch()
        self.songs_layout.addWidget(empty)
        self.songs_layout.addStretch()

        self.songs_count.setText("0 músicas")

    def show_loading_songs(self):
        self.clear_layout(self.songs_layout)

        loading = QLabel("Carregando músicas...")
        loading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        loading.setStyleSheet(
            f"color: {MUTED}; background: transparent; border: none;"
        )

        self.songs_layout.addStretch()
        self.songs_layout.addWidget(loading)
        self.songs_layout.addStretch()

        self.songs_count.setText("Carregando...")

    def show_songs_error(self, message):
        self.clear_layout(self.songs_layout)
        error = QLabel(f"Não foi possível carregar as músicas.\n{message}")
        error.setAlignment(Qt.AlignmentFlag.AlignCenter)
        error.setWordWrap(True)
        error.setStyleSheet("color: #E87979; background: transparent; border: none;")
        self.songs_layout.addStretch()
        self.songs_layout.addWidget(error)
        self.songs_layout.addStretch()
        self.songs_count.setText("Falha ao carregar")

    def set_songs(self, songs):
        self.clear_layout(self.songs_layout)

        songs = songs or []

        songs.sort(
            key=lambda song: song.get("id", 0)
        )

        self.songs_count.setText(
            f"{len(songs)} música(s)"
        )

        if not songs:
            self.show_empty_songs()
            return

        for index, song in enumerate(songs, start=1):
            title = song.get("title") or "Música"
            singer = clean_singer(song.get("singer"))
            second_title = song.get("second_title")
            is_medley = bool(song.get("is_medley", False))

            card = QFrame()
            card.setStyleSheet(f"""
                QFrame {{
                    background: #090909;
                    border: 1px solid {BORDER};
                    border-radius: 9px;
                }}
            """)

            card_layout = QHBoxLayout(card)
            card_layout.setContentsMargins(14, 12, 14, 12)
            card_layout.setSpacing(13)

            number = QLabel(f"{index:02d}")
            number.setFixedWidth(28)
            number.setAlignment(Qt.AlignmentFlag.AlignCenter)
            number.setFont(app_font(11, 700))
            number.setStyleSheet(f"""
                color: {self.accent};
                background: #111811;
                border: 1px solid {self.accent};
                border-radius: 6px;
                padding: 7px 3px;
            """)

            text_area = QVBoxLayout()
            text_area.setSpacing(5)

            song_title = QLabel(str(title))
            song_title.setWordWrap(True)
            song_title.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            song_title.setFont(app_font(11, 700))
            song_title.setStyleSheet("""
                color: #FFFFFF;
                background: transparent;
                border: none;
            """)

            song_author = QLabel(str(singer))
            song_author.setWordWrap(True)
            song_author.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            song_author.setFont(app_font(9))
            song_author.setStyleSheet("""
                color: #888888;
                background: transparent;
                border: none;
            """)

            text_area.addWidget(song_title)
            text_area.addWidget(song_author)

            card_layout.addWidget(number)
            card_layout.addLayout(text_area, 1)

            if is_medley:
                medley_text = "MEDLEY"

                if second_title:
                    medley_text = f"MEDLEY · {second_title}"

                medley = QLabel(medley_text)
                medley.setWordWrap(True)
                medley.setTextInteractionFlags(
                    Qt.TextInteractionFlag.TextSelectableByMouse
                )
                medley.setFont(app_font(8, 700))
                medley.setStyleSheet(f"""
                    color: {self.accent};
                    background: #101810;
                    border: 1px solid {self.accent};
                    border-radius: 5px;
                    padding: 5px 8px;
                """)

                card_layout.addWidget(
                    medley,
                    0,
                    Qt.AlignmentFlag.AlignVCenter
                )

            self.songs_layout.addWidget(card)

        self.songs_layout.addStretch()
