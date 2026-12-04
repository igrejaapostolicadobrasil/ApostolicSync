from PySide6.QtWidgets import (
    QWidget,
    QFrame,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QLineEdit,
)

from PySide6.QtWidgets import (
    QFrame, QLabel, QPushButton, QLineEdit,
    QVBoxLayout, QSizePolicy
)
from PySide6.QtCore import Qt
import re

from .theme import (
    TEXT, MUTED, BORDER, SURFACE,
    DEFAULT_ACCENT, app_font
)


def clean_singer(value):
    singer = str(value or "").strip()
    singer = re.sub(
        r"^(?:autor(?:\s*/\s*int[eé]rprete)?|int[eé]rprete)\s*:?\s*",
        "",
        singer,
        flags=re.IGNORECASE,
    ).strip()

    if not singer or singer.casefold() == "não informado":
        return "Não informado"

    return singer


class Card(QFrame):
    """Cartão reutilizável para agrupar informações."""

    def __init__(self, parent=None, padding=20):
        super().__init__(parent)

        self.setObjectName("Card")
        self.setFrameShape(QFrame.Shape.NoFrame)

        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(
            padding, padding, padding, padding
        )
        self.layout.setSpacing(14)

        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred
        )


class SectionTitle(QLabel):
    """Título de seção."""

    def __init__(self, text, parent=None):
        super().__init__(text, parent)

        self.setObjectName("SectionTitle")
        self.setFont(app_font(12, weight=700))


class PageTitle(QWidget):
    """Título e subtítulo de uma página."""

    def __init__(self, title, subtitle="", parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("PageTitle")
        self.title_label.setFont(app_font(23, weight=700))
        layout.addWidget(self.title_label)

        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setObjectName("PageSubtitle")
        self.subtitle_label.setFont(app_font(9))

        if subtitle:
            layout.addWidget(self.subtitle_label)


class PrimaryButton(QPushButton):
    """Botão principal com a cor de destaque."""

    def __init__(self, text, parent=None):
        super().__init__(text, parent)

        self.setObjectName("PrimaryButton")
        self.setMinimumHeight(42)
        self.setCursor(Qt.CursorShape.PointingHandCursor)


class SecondaryButton(QPushButton):
    """Botão secundário."""

    def __init__(self, text, parent=None):
        super().__init__(text, parent)

        self.setMinimumHeight(42)
        self.setCursor(Qt.CursorShape.PointingHandCursor)


class SidebarButton(QPushButton):
    """Botão de navegação lateral."""

    def __init__(self, text, parent=None):
        super().__init__(text, parent)

        self.setObjectName("SidebarButton")
        self.setCheckable(True)
        self.setMinimumHeight(43)
        self.setCursor(Qt.CursorShape.PointingHandCursor)


class TextField(QLineEdit):
    """Campo de texto padronizado."""

    def __init__(self, placeholder="", parent=None):
        super().__init__(parent)

        self.setPlaceholderText(placeholder)
        self.setMinimumHeight(43)
        self.setClearButtonEnabled(True)


class StatusLabel(QLabel):
    """Indicador visual de estado com cor personalizável."""

    def __init__(self, text="Desconectado", parent=None):
        super().__init__(text, parent)

        self.accent = DEFAULT_ACCENT
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumHeight(30)
        self.set_status(False)

    def set_accent(self, color):
        self.accent = color
        self.set_status("Conectado" in self.text())

    def set_status(self, connected):
        if connected:
            self.setText("●  Conectado")
            self.setStyleSheet(f"""
                QLabel {{
                    color: {self.accent};
                    background-color: #142014;
                    border: 1px solid {self.accent};
                    border-radius: 8px;
                    padding: 6px 12px;
                    font-weight: 600;
                }}
            """)
        else:
            self.setText("●  Desconectado")
            self.setStyleSheet("""
                QLabel {
                    color: #E65A5A;
                    background-color: #241414;
                    border: 1px solid #452424;
                    border-radius: 8px;
                    padding: 6px 12px;
                    font-weight: 600;
                }
            """)


def clear_layout(layout):
    """Remove os widgets de um layout sem destruir o próprio layout."""

    while layout.count():
        item = layout.takeAt(0)

        widget = item.widget()
        child_layout = item.layout()

        if widget is not None:
            widget.deleteLater()

        elif child_layout is not None:
            clear_layout(child_layout)
