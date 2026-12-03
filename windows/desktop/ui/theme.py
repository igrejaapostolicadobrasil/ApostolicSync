
from PySide6.QtGui import QColor, QFont

BACKGROUND = "#000000"
SURFACE = "#111111"
SURFACE_HOVER = "#191919"
BORDER = "#252525"

TEXT = "#FFFFFF"
MUTED = "#888888"

DEFAULT_ACCENT = "#80C878"


def normalize_accent(value):
    value = str(value).strip()

    if not value.startswith("#"):
        value = f"#{value}"

    if len(value) != 7:
        return DEFAULT_ACCENT

    color = QColor(value)

    if not color.isValid():
        return DEFAULT_ACCENT

    return color.name().upper()


def app_font(size=10, weight=QFont.Weight.Normal):
    font = QFont("Segoe UI", size)

    if isinstance(weight, int):
        weight = QFont.Weight(weight)

    font.setWeight(weight)
    return font


def build_stylesheet(accent=DEFAULT_ACCENT):
    accent = normalize_accent(accent)

    return f"""
    QWidget {{
        background-color: {BACKGROUND};
        color: {TEXT};
        font-family: "Segoe UI";
        font-size: 10pt;
    }}

    QMainWindow {{
        background-color: {BACKGROUND};
    }}

    QFrame#Card {{
        background-color: {SURFACE};
        border: 1px solid {BORDER};
        border-radius: 14px;
    }}

    QLabel#PageTitle {{
        color: {TEXT};
        font-size: 23pt;
        font-weight: 700;
        background: transparent;
    }}

    QLabel#PageSubtitle {{
        color: {MUTED};
        font-size: 9pt;
        background: transparent;
    }}

    QLabel#SectionTitle {{
        color: {TEXT};
        font-size: 12pt;
        font-weight: 600;
        background: transparent;
    }}

    QLabel#Muted {{
        color: {MUTED};
        background: transparent;
    }}

    QPushButton {{
        background-color: {SURFACE};
        color: {TEXT};
        border: 1px solid {BORDER};
        border-radius: 9px;
        padding: 10px 16px;
        font-weight: 600;
    }}

    QPushButton:hover {{
        background-color: {SURFACE_HOVER};
        border-color: {accent};
    }}

    QPushButton:pressed {{
        background-color: {BACKGROUND};
    }}

    QPushButton:disabled {{
        color: #555555;
        background-color: #101010;
        border-color: #202020;
    }}

    QPushButton#PrimaryButton {{
        background-color: {accent};
        color: #000000;
        border: none;
        font-weight: 700;
    }}

    QPushButton#PrimaryButton:hover {{
        border: 1px solid #FFFFFF;
    }}

    QPushButton#PrimaryButton:pressed {{
        background-color: {SURFACE};
        color: {accent};
        border: 1px solid {accent};
    }}

    QPushButton#SidebarButton {{
        text-align: left;
        padding: 12px 14px;
        background-color: transparent;
        border: none;
        border-radius: 9px;
        color: {MUTED};
        font-weight: 500;
    }}

    QPushButton#SidebarButton:hover {{
        background-color: {SURFACE_HOVER};
        color: {TEXT};
    }}

    QPushButton#SidebarButton:checked {{
        background-color: {SURFACE};
        color: {accent};
        border: 1px solid {BORDER};
        font-weight: 700;
    }}

    QLineEdit, QPlainTextEdit, QTextEdit {{
        background-color: #090909;
        color: {TEXT};
        border: 1px solid {BORDER};
        border-radius: 9px;
        padding: 11px;
        selection-background-color: {accent};
        selection-color: #000000;
    }}

    QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus {{
        border: 1px solid {accent};
    }}

    QLineEdit:disabled {{
        color: #555555;
    }}

    QSpinBox {{
        background-color: #090909;
        color: {TEXT};
        border: 1px solid {BORDER};
        border-radius: 9px;
        padding: 7px 10px;
    }}

    QSpinBox:focus {{
        border: 1px solid {accent};
    }}

    QSpinBox::up-button, QSpinBox::down-button {{
        background-color: {SURFACE};
        border: none;
        width: 20px;
    }}

    QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
        background-color: {SURFACE_HOVER};
    }}

    QScrollArea {{
        background-color: transparent;
        border: none;
    }}

    QScrollBar:vertical {{
        background: {BACKGROUND};
        width: 7px;
        margin: 2px;
    }}

    QScrollBar::handle:vertical {{
        background: #333333;
        border-radius: 3px;
        min-height: 25px;
    }}

    QScrollBar::handle:vertical:hover {{
        background: {accent};
    }}

    QScrollBar::add-line:vertical,
    QScrollBar::sub-line:vertical {{
        height: 0px;
    }}

    QCheckBox {{
        spacing: 8px;
        color: {TEXT};
        background: transparent;
    }}

    QCheckBox::indicator {{
        width: 17px;
        height: 17px;
        border: 1px solid {BORDER};
        border-radius: 5px;
        background: {SURFACE};
    }}

    QCheckBox::indicator:checked {{
        background: {accent};
        border-color: {accent};
    }}

    QComboBox {{
        background-color: #090909;
        color: {TEXT};
        border: 1px solid {BORDER};
        border-radius: 9px;
        padding: 9px;
    }}

    QComboBox:focus {{
        border-color: {accent};
    }}

    QComboBox QAbstractItemView {{
        background-color: {SURFACE};
        color: {TEXT};
        selection-background-color: {accent};
        selection-color: #000000;
    }}

    QTableWidget {{
        background-color: {SURFACE};
        alternate-background-color: #151515;
        color: {TEXT};
        border: 1px solid {BORDER};
        border-radius: 10px;
        gridline-color: {BORDER};
        selection-background-color: {accent};
        selection-color: #000000;
    }}

    QHeaderView::section {{
        background-color: #090909;
        color: {MUTED};
        border: none;
        border-bottom: 1px solid {BORDER};
        padding: 10px;
        font-weight: 600;
    }}

    QToolTip {{
        background-color: {SURFACE};
        color: {TEXT};
        border: 1px solid {BORDER};
        padding: 5px;
    }}
    """
