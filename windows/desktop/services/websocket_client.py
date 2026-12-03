
import json
import threading

import websocket

from PySide6.QtCore import QThread, Signal


class WebSocketClient(QThread):
    song_received = Signal(dict)
    connection_changed = Signal(bool, str)

    def __init__(self, port=8000, parent=None):
        super().__init__(parent)

        self.port = int(port)
        self.url = f"ws://127.0.0.1:{self.port}/ws"

        self.stop_event = threading.Event()
        self.socket_app = None

    def on_open(self, ws):
        self.connection_changed.emit(
            True,
            "Conexão em tempo real estabelecida"
        )

    def on_message(self, ws, message):
        try:
            data = json.loads(message)
        except (json.JSONDecodeError, TypeError):
            return

        if not isinstance(data, dict):
            return

        if data.get("type") == "song_registered":
            self.song_received.emit(data)

    def on_error(self, ws, error):
        self.connection_changed.emit(
            False,
            str(error)
        )

    def on_close(self, ws, status_code, message):
        self.connection_changed.emit(
            False,
            "Conexão em tempo real encerrada"
        )

    def run(self):
        while not self.stop_event.is_set():

            self.socket_app = websocket.WebSocketApp(
                self.url,
                on_open=self.on_open,
                on_message=self.on_message,
                on_error=self.on_error,
                on_close=self.on_close
            )

            try:
                self.socket_app.run_forever(
                    ping_interval=20,
                    ping_timeout=10
                )

            except Exception as error:
                self.connection_changed.emit(
                    False,
                    str(error)
                )

            self.socket_app = None

            if not self.stop_event.is_set():
                self.stop_event.wait(3)

    def stop(self):
        self.stop_event.set()

        if self.socket_app:
            self.socket_app.close()

        if self.isRunning():
            self.wait(3000)
