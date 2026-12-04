
import socket
import sys
from pathlib import Path

from PySide6.QtCore import Qt, Signal, QByteArray
from PySide6.QtGui import QIcon, QPixmap, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QSizePolicy
)

from .components import SidebarButton
from .theme import app_font, DEFAULT_ACCENT
from ..services.app_info import APP_VERSION


ICONS = {
    "dashboard": """
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
            <path d="M3 10.5L12 3l9 7.5" fill="none"
                stroke="{color}" stroke-width="1.7"
                stroke-linecap="round" stroke-linejoin="round"/>
            <path d="M5.5 9.5V21h13V9.5M9 21v-7h6v7"
                fill="none" stroke="{color}" stroke-width="1.7"
                stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
    """,
    "history": """
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
            <path d="M4 5.5h16M4 10h16M4 14.5h10M4 19h10"
                fill="none" stroke="{color}" stroke-width="1.7"
                stroke-linecap="round"/>
            <path d="M19 15v5m-2.5-2.5H21.5"
                fill="none" stroke="{color}" stroke-width="1.7"
                stroke-linecap="round"/>
        </svg>
    """,
    "logs": """
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
            <path d="M5 4h14v16H5zM8 8h8M8 12h8M8 16h5"
                fill="none" stroke="{color}" stroke-width="1.7"
                stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
    """,
    "settings": """
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
            <path d="
                M19.14 12.94
                C19.18 12.63 19.2 12.32 19.2 12
                C19.2 11.68 19.18 11.37 19.13 11.06
                L21.16 9.48 L19.24 6.16 L16.82 7.13
                C16.32 6.75 15.76 6.43 15.16 6.2
                L14.8 3.65 H10.96 L10.6 6.2
                C10 6.43 9.44 6.75 8.94 7.13
                L6.52 6.16 L4.6 9.48 L6.63 11.06
                C6.58 11.37 6.56 11.68 6.56 12
                C6.56 12.32 6.58 12.63 6.63 12.94
                L4.6 14.52 L6.52 17.84 L8.94 16.87
                C9.44 17.25 10 17.57 10.6 17.8
                L10.96 20.35 H14.8 L15.16 17.8
                C15.76 17.57 16.32 17.25 16.82 16.87
                L19.24 17.84 L21.16 14.52 Z"
                fill="none" stroke="{color}" stroke-width="1.5"
                stroke-linecap="round" stroke-linejoin="round"/>
            <circle cx="12.88" cy="12" r="2.7"
                fill="none" stroke="{color}" stroke-width="1.5"/>
        </svg>
    """,
}


def resource_path(relative_path):
    """Localiza recursos tanto no projeto quanto no executável."""
    if getattr(sys, "frozen", False):
        base_path = Path(sys._MEIPASS)
    else:
        base_path = Path(__file__).resolve().parents[3]

    return base_path / relative_path


def create_icon(svg_source, size=22):
    renderer = QSvgRenderer(
        QByteArray(svg_source.encode("utf-8"))
    )

    pixmap = QPixmap(size * 2, size * 2)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter)
    painter.end()

    return QIcon(pixmap)


class Sidebar(QFrame):
    page_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.accent = DEFAULT_ACCENT
        self.current_page = "dashboard"

        self.setObjectName("Sidebar")
        self.setFixedWidth(245)

        self.setStyleSheet("""
            QFrame#Sidebar {
                background-color: transparent;
                border-right: 1px solid #222222;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(17, 25, 17, 20)
        layout.setSpacing(8)

        # Cabeçalho com logo e nome
        brand_layout = QHBoxLayout()
        brand_layout.setContentsMargins(0, 0, 0, 0)
        brand_layout.setSpacing(9)

        self.logo_label = QLabel()
        self.logo_label.setFixedSize(38, 38)
        self.logo_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.logo_label.setStyleSheet(
            "background: transparent; border: none;"
        )

        logo_path = resource_path(
            "branding/rounded-apostolicsync-icon.png"
        )

        logo_pixmap = QPixmap(str(logo_path))

        if not logo_pixmap.isNull():
            logo_pixmap = logo_pixmap.scaled(
                38,
                38,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            self.logo_label.setPixmap(logo_pixmap)

        brand = QLabel("ApostolicSync")
        brand.setFont(app_font(17, weight=700))
        brand.setStyleSheet(
            "color: #FFFFFF; background: transparent;"
        )

        brand_layout.addWidget(self.logo_label)
        brand_layout.addWidget(brand)
        brand_layout.addStretch()

        layout.addLayout(brand_layout)

        self.subtitle = QLabel("SISTEMA LOCAL")
        self.subtitle.setFont(app_font(8, weight=600))

        layout.addWidget(self.subtitle)
        layout.addSpacing(34)

        section = QLabel("MENU PRINCIPAL")
        section.setFont(app_font(8, weight=700))
        section.setStyleSheet("""
            color: #666666;
            background: transparent;
            letter-spacing: 1px;
        """)

        layout.addWidget(section)
        layout.addSpacing(8)

        self.buttons = {}

        pages = [
            ("dashboard", "Início"),
            ("history", "Histórico"),
            ("logs", "Logs"),
            ("settings", "Configurações"),
        ]

        for page_id, label in pages:
            button = SidebarButton(label)
            button.setMinimumHeight(46)
            button.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Fixed
            )

            button.clicked.connect(
                lambda checked=False, p=page_id: self.select_page(p)
            )

            self.buttons[page_id] = button
            layout.addWidget(button)

        layout.addStretch()

        separator = QFrame()
        separator.setFixedHeight(1)
        separator.setStyleSheet(
            "background-color: #222222; border: none;"
        )
        layout.addWidget(separator)

        station_title = QLabel("ESTAÇÃO LOCAL  •  DESKTOP")
        station_title.setFont(app_font(8, weight=700))
        station_title.setStyleSheet("""
            color: #666666;
            background: transparent;
            letter-spacing: 1px;
        """)

        computer_name = socket.gethostname()

        self.computer_label = QLabel(computer_name)
        self.computer_label.setFont(app_font(11, weight=600))
        self.computer_label.setStyleSheet("""
            color: #FFFFFF;
            background: transparent;
        """)
        self.computer_label.setWordWrap(True)
        self.computer_label.setToolTip(computer_name)

        layout.addSpacing(13)
        layout.addWidget(station_title)
        layout.addWidget(self.computer_label)
        layout.addSpacing(8)

        self.version_label = QLabel(f"v{APP_VERSION}")
        self.version_label.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.version_label.setFont(app_font(8, weight=600))
        self.version_label.setStyleSheet("""
            color: #777777;
            background: transparent;
        """)
        layout.addWidget(self.version_label)

        self.set_accent(self.accent)
        self.select_page("dashboard")

    def set_accent(self, color):
        self.accent = color

        self.subtitle.setStyleSheet(f"""
            color: {self.accent};
            letter-spacing: 2px;
            background: transparent;
        """)

        for page_id, button in self.buttons.items():
            icon_color = (
                self.accent
                if page_id == self.current_page
                else "#999999"
            )

            button.setIcon(
                create_icon(
                    ICONS[page_id].format(color=icon_color)
                )
            )

    def select_page(self, page_id):
        if page_id not in self.buttons:
            return

        self.current_page = page_id

        for key, button in self.buttons.items():
            button.setChecked(key == page_id)

        self.set_accent(self.accent)
        self.page_changed.emit(page_id)

