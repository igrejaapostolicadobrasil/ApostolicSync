import logging
from collections import deque
from pathlib import Path

from PySide6.QtCore import Qt, Signal, Slot
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QComboBox,
    QPushButton,
    QPlainTextEdit,
    QFileDialog,
)

from .theme import TEXT, MUTED, BORDER, DEFAULT_ACCENT, app_font


class QtLogHandler(logging.Handler):
    def __init__(self, signal):
        super().__init__(logging.DEBUG)
        self.signal = signal

    def emit(self, record):
        try:
            self.signal.emit(self.format(record), record.levelno)
        except RuntimeError:
            self.handleError(record)


class LogsPage(QWidget):
    log_received = Signal(str, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.accent = DEFAULT_ACCENT
        self.entries = deque(maxlen=5000)
        self.setStyleSheet("background: transparent;")

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 28)
        root.setSpacing(16)

        title = QLabel("Logs do aplicativo")
        title.setFont(app_font(24, 700))
        title.setStyleSheet(
            f"color: {TEXT}; background: transparent; border: none;"
        )

        subtitle = QLabel(
            "Acompanhe eventos, avisos e erros durante o uso do ApostolicSync."
        )
        subtitle.setFont(app_font(9))
        subtitle.setStyleSheet(
            f"color: {MUTED}; background: transparent; border: none;"
        )

        root.addWidget(title)
        root.addWidget(subtitle)

        controls = QHBoxLayout()
        controls.setSpacing(9)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Buscar nos logs...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setMinimumHeight(38)
        self.search_input.textChanged.connect(self.refresh)
        controls.addWidget(self.search_input, 1)

        self.level_filter = QComboBox()
        for label, level in (
            ("Todos os níveis", logging.NOTSET),
            ("Informações e acima", logging.INFO),
            ("Avisos e acima", logging.WARNING),
            ("Erros e acima", logging.ERROR),
            ("Críticos", logging.CRITICAL),
        ):
            self.level_filter.addItem(label, level)
        self.level_filter.setMinimumHeight(38)
        self.level_filter.currentIndexChanged.connect(self.refresh)
        controls.addWidget(self.level_filter)

        self.copy_button = QPushButton("Copiar seleção")
        self.clear_button = QPushButton("Limpar")
        self.export_button = QPushButton("Exportar")
        for button in (self.copy_button, self.clear_button, self.export_button):
            button.setMinimumHeight(38)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_button.clicked.connect(self.copy_selection)
        self.clear_button.clicked.connect(self.clear_logs)
        self.export_button.clicked.connect(self.export_logs)
        controls.addWidget(self.copy_button)
        controls.addWidget(self.clear_button)
        controls.addWidget(self.export_button)
        root.addLayout(controls)

        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setMaximumBlockCount(5000)
        self.output.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.output.setStyleSheet(f"""
            QPlainTextEdit {{
                color: {TEXT};
                background: #080808;
                border: 1px solid {BORDER};
                border-radius: 9px;
                padding: 10px;
                selection-background-color: {self.accent};
            }}
        """)
        root.addWidget(self.output, 1)

        self.count_label = QLabel("0 registros")
        self.count_label.setFont(app_font(8))
        self.count_label.setStyleSheet(
            f"color: {MUTED}; background: transparent;"
        )
        root.addWidget(self.count_label)

        self.log_received.connect(self.append_log)
        self.apply_accent(self.accent)

    def apply_accent(self, accent):
        self.accent = accent
        self.output.setStyleSheet(f"""
            QPlainTextEdit {{
                color: {TEXT};
                background: #080808;
                border: 1px solid {BORDER};
                border-radius: 9px;
                padding: 10px;
                selection-background-color: {self.accent};
            }}
        """)

    @Slot(str, int)
    def append_log(self, message, level):
        self.entries.append((message, level))
        if self.search_input.text().strip() or self.level_filter.currentData():
            self.refresh()
            return

        self.output.appendPlainText(message)
        self.update_count()

    def refresh(self, *_):
        query = self.search_input.text().strip().casefold()
        minimum_level = self.level_filter.currentData() or logging.NOTSET
        visible = [
            message
            for message, level in self.entries
            if level >= minimum_level
            and (not query or query in message.casefold())
        ]
        self.output.setPlainText("\n".join(visible))
        self.update_count(len(visible))

    def update_count(self, visible_count=None):
        count = len(self.entries) if visible_count is None else visible_count
        self.count_label.setText(
            f"{count} registro" if count == 1 else f"{count} registros"
        )

    def copy_selection(self):
        self.output.copy()

    def clear_logs(self):
        self.entries.clear()
        self.output.clear()
        self.update_count(0)

    def export_logs(self):
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar logs",
            str(Path.home() / "apostolicsync.log"),
            "Arquivo de log (*.log);;Arquivo de texto (*.txt)",
        )
        if not filename:
            return

        try:
            Path(filename).write_text(
                "\n".join(message for message, _ in self.entries),
                encoding="utf-8",
            )
        except OSError as error:
            logging.getLogger("apostolicsync").error(
                "Não foi possível exportar os logs: %s", error
            )
