from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton
)


class AppDialog(QDialog):

    def __init__(
        self,
        parent,
        title,
        message,
        accent="#80C878",
        confirm_text="Continuar",
        cancel_text=None,
        danger=False
    ):
        super().__init__(parent)

        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(390)
        self.setMaximumWidth(480)

        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
        )

        self.setStyleSheet("""
            QDialog {
                background-color: #090909;
                border: 1px solid #303030;
                border-radius: 12px;
            }
            QLabel {
                color: #FFFFFF;
                background: transparent;
                border: none;
            }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 20)
        root.setSpacing(15)

        title_label = QLabel(title)
        title_label.setStyleSheet("""
            font-size: 14pt;
            font-weight: 700;
            color: #FFFFFF;
        """)

        message_label = QLabel(message)
        message_label.setWordWrap(True)
        message_label.setStyleSheet("""
            font-size: 10pt;
            color: #AAAAAA;
            line-height: 1.4;
        """)

        root.addWidget(title_label)
        root.addWidget(message_label)

        buttons = QHBoxLayout()
        buttons.setSpacing(9)
        buttons.addStretch()

        if cancel_text:
            cancel_button = QPushButton(cancel_text)
            cancel_button.setCursor(
                Qt.CursorShape.PointingHandCursor
            )
            cancel_button.setMinimumHeight(36)
            cancel_button.setStyleSheet("""
                QPushButton {
                    color: #FFFFFF;
                    background: #191919;
                    border: 1px solid #383838;
                    border-radius: 7px;
                    padding: 7px 16px;
                }
                QPushButton:hover {
                    background: #252525;
                }
            """)
            cancel_button.clicked.connect(self.reject)
            buttons.addWidget(cancel_button)

        confirm_button = QPushButton(confirm_text)
        confirm_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        confirm_button.setMinimumHeight(36)

        if danger:
            button_color = "#E87979"
            text_color = "#000000"
        else:
            button_color = accent
            text_color = "#000000"

        confirm_button.setStyleSheet(f"""
            QPushButton {{
                color: {text_color};
                background: {button_color};
                border: 1px solid {button_color};
                border-radius: 7px;
                padding: 7px 16px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background: {button_color};
            }}
        """)

        confirm_button.clicked.connect(self.accept)
        buttons.addWidget(confirm_button)

        root.addLayout(buttons)

    @staticmethod
    def confirm(
        parent,
        title,
        message,
        accent="#80C878",
        danger=False
    ):
        dialog = AppDialog(
            parent,
            title,
            message,
            accent=accent,
            confirm_text="Confirmar",
            cancel_text="Cancelar",
            danger=danger
        )

        return dialog.exec() == QDialog.DialogCode.Accepted

    @staticmethod
    def show(
        parent,
        title,
        message,
        accent="#80C878",
        button_text="Entendi",
        danger=False
    ):
        dialog = AppDialog(
            parent,
            title,
            message,
            accent=accent,
            confirm_text=button_text,
            danger=danger
        )

        dialog.exec()