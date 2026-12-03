import json
import os
import queue
import socket
import threading
import urllib.request
import tkinter as tk
from tkinter import ttk, messagebox
from urllib.parse import urlparse
from datetime import datetime
import socket

import websocket


# ============================================================
# CAMINHOS E CORES
# ============================================================

WINDOWS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOGS_DIR = os.path.join(WINDOWS_DIR, "logs")

# Preto absoluto em toda a interface
BG = "#000000"
SIDEBAR = "#000000"
HEADER = "#000000"
CARD = "#000000"
CARD_ALT = "#000000"
INPUT_BG = "#000000"

# Contornos discretos
BORDER = "#1B1B1B"
BORDER_ACTIVE = "#303030"

WHITE = "#FFFFFF"
MUTED = "#888888"
GREEN = "#80C878"
GREEN_DARK = "#18351D"
RED = "#E65A5A"
YELLOW = "#E6B85C"


class ApostolicSyncDesktop:

    def __init__(self, root):
        self.root = root
        self.root.title("ApostolicSync")
        self.root.geometry("1280x800")
        self.root.minsize(980, 650)
        self.root.configure(bg=BG)

        self.server_url = ""
        self.service_id = None
        self.ws = None
        self.events = queue.Queue()
        self.connected = False
        self.song_count = 0

        self.ws_generation = 0
        self.reconnect_attempt = 0
        self.reconnect_after_id = None
        self.reconnect_delays = [2, 4, 8, 15]

        self.current_page = "home"

        self.setup_style()
        self.show_connection_screen()

        self.root.after(150, self.process_events)
        self.root.protocol("WM_DELETE_WINDOW", self.close_app)

    # ========================================================
    # ESTILO
    # ========================================================

    def setup_style(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure(
            "Songs.Treeview",
            background=BG,
            foreground=WHITE,
            fieldbackground=BG,
            borderwidth=0,
            relief="flat",
            rowheight=45,
            font=("Segoe UI", 10)
        )

        style.configure(
            "Songs.Treeview.Heading",
            background=BG,
            foreground=MUTED,
            relief="flat",
            borderwidth=0,
            font=("Segoe UI", 9, "bold"),
            padding=(12, 14)
        )

        style.map(
            "Songs.Treeview",
            background=[("selected", GREEN_DARK)],
            foreground=[("selected", WHITE)]
        )

        style.configure(
            "Vertical.TScrollbar",
            background=BG,
            troughcolor=BG,
            bordercolor=BG,
            arrowcolor=MUTED,
            relief="flat"
        )

        style.map(
            "Vertical.TScrollbar",
            background=[("active", BORDER_ACTIVE)]
        )

    def label(
        self,
        parent,
        text,
        size=11,
        color=WHITE,
        bold=False,
        bg=None
    ):
        return tk.Label(
            parent,
            text=text,
            bg=BG if bg is None else bg,
            fg=color,
            font=(
                "Segoe UI",
                size,
                "bold" if bold else "normal"
            ),
            anchor="w"
        )

    def button(
        self,
        parent,
        text,
        command,
        bg=BG,
        fg=WHITE,
        width=None,
        border=BORDER
    ):
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=bg,
            activeforeground=fg,
            relief="flat",
            borderwidth=0,
            highlightthickness=1,
            highlightbackground=border,
            highlightcolor=border,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
            padx=17,
            pady=11,
            width=width
        )

    def make_card(self, parent, padding=20):
        return tk.Frame(
            parent,
            bg=BG,
            padx=padding,
            pady=padding,
            highlightbackground=BORDER,
            highlightthickness=1
        )

    def clear_screen(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    def add_separator(self, parent, pady=12):
        separator = tk.Frame(
            parent,
            bg=BORDER,
            height=1
        )
        separator.pack(fill="x", pady=pady)
        return separator

    # ========================================================
    # DATA E HORÁRIO
    # ========================================================

    def format_date(self, value):
        if not value:
            return "--/--/----"

        try:
            parsed = datetime.fromisoformat(
                str(value).replace("Z", "+00:00")
            )
            return parsed.strftime("%d/%m/%Y")
        except (ValueError, TypeError):
            return str(value)

    def format_time(self, value):
        if not value:
            return "--:--"

        try:
            parsed = datetime.fromisoformat(
                str(value).replace("Z", "+00:00")
            )
            return parsed.strftime("%H:%M")
        except (ValueError, TypeError):
            return str(value)[:5]

    def format_datetime(self, value):
        if not value:
            return "Horário indisponível"

        try:
            parsed = datetime.fromisoformat(
                str(value).replace("Z", "+00:00")
            )
            return parsed.strftime("%d/%m/%Y às %H:%M")
        except (ValueError, TypeError):
            return str(value)

    # ========================================================
    # REDE
    # ========================================================

    def normalize_url(self, address):
        address = address.strip().rstrip("/")

        if not address.startswith(("http://", "https://")):
            address = "http://" + address

        parsed = urlparse(address)

        if not parsed.hostname:
            raise ValueError("Endereço do servidor inválido.")

        return address

    def http_request(self, endpoint, method="GET"):
        request = urllib.request.Request(
            self.server_url + endpoint,
            data=None,
            method=method,
            headers={"Accept": "application/json"}
        )

        with urllib.request.urlopen(request, timeout=8) as response:
            content = response.read().decode("utf-8")
            return json.loads(content) if content else {}

    def get_local_ip(self):
        sock = socket.socket(
            socket.AF_INET,
            socket.SOCK_DGRAM
        )

        try:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]

        except OSError:
            try:
                return socket.gethostbyname(
                    socket.gethostname()
                )
            except OSError:
                return "Não identificado"

        finally:
            sock.close()

    def get_server_port(self):
        try:
            parsed = urlparse(self.server_url)

            if parsed.port:
                return parsed.port

            return 443 if parsed.scheme == "https" else 80

        except ValueError:
            return 8000

    # ========================================================
    # TELA DE CONEXÃO
    # ========================================================

    def show_connection_screen(self):
        self.clear_screen()

        background = tk.Frame(self.root, bg=BG)
        background.pack(fill="both", expand=True)

        container = tk.Frame(background, bg=BG)
        container.place(
            relx=0.5,
            rely=0.48,
            anchor="center"
        )

        # Marca
        brand = tk.Frame(container, bg=BG)
        brand.pack(pady=(0, 9))

        tk.Label(
            brand,
            text="♪",
            bg=BG,
            fg=GREEN,
            font=("Segoe UI", 34, "bold")
        ).pack(side="left", padx=(0, 12))

        self.label(
            brand,
            "ApostolicSync",
            25,
            WHITE,
            True,
            BG
        ).pack(side="left")

        self.label(
            container,
            "CENTRAL DE CONTROLE",
            9,
            MUTED,
            True,
            BG
        ).pack(pady=(0, 35))

        # Cartão de conexão
        card = self.make_card(container, 32)
        card.pack(fill="x")

        self.label(
            card,
            "Conectar ao servidor",
            19,
            WHITE,
            True
        ).pack(anchor="w")

        self.label(
            card,
            "Conecte este computador ao dispositivo principal.",
            10,
            MUTED
        ).pack(anchor="w", pady=(7, 27))

        self.label(
            card,
            "ENDEREÇO DO SERVIDOR",
            9,
            MUTED,
            True
        ).pack(anchor="w")

        self.url_entry = tk.Entry(
            card,
            width=43,
            font=("Segoe UI", 12),
            bg=BG,
            fg=WHITE,
            insertbackground=WHITE,
            relief="flat",
            borderwidth=0,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=GREEN
        )

        self.url_entry.pack(
            fill="x",
            ipady=13,
            pady=(9, 22)
        )

        self.url_entry.insert(
            0,
            self.server_url or "http://127.0.0.1:8000"
        )

        self.connect_button = self.button(
            card,
            "Conectar ao servidor",
            self.connect_to_server,
            GREEN,
            BG,
            border=GREEN
        )
        self.connect_button.pack(fill="x")

        self.connection_status = self.label(
            card,
            "",
            10,
            MUTED
        )
        self.connection_status.pack(pady=(18, 0))

        self.url_entry.bind(
            "<Return>",
            lambda event: self.connect_to_server()
        )

    def connect_to_server(self):
        try:
            self.server_url = self.normalize_url(
                self.url_entry.get()
            )

            self.connect_button.config(
                state="disabled",
                text="Conectando..."
            )

            self.connection_status.config(
                text="Verificando servidor..."
            )

            threading.Thread(
                target=self.verify_server,
                daemon=True
            ).start()

        except Exception as error:
            messagebox.showerror("Erro", str(error))

    def verify_server(self):
        try:
            response = self.http_request("/")
            self.events.put(("server_ok", response))
        except Exception as error:
            self.events.put(("server_error", str(error)))

    # ========================================================
    # ESTRUTURA PRINCIPAL
    # ========================================================

    def show_dashboard(self):
        self.clear_screen()

        self.main_shell = tk.Frame(
            self.root,
            bg=BG
        )
        self.main_shell.pack(
            fill="both",
            expand=True
        )

        # Cabeçalho superior
        header = tk.Frame(
            self.main_shell,
            bg=BG,
            height=68,
            padx=27,
            highlightbackground=BORDER,
            highlightthickness=0
        )
        header.pack(fill="x")
        header.pack_propagate(False)

        brand = tk.Frame(header, bg=BG)
        brand.pack(side="left", fill="y")

        tk.Label(
            brand,
            text="♪",
            bg=BG,
            fg=GREEN,
            font=("Segoe UI", 22, "bold")
        ).pack(side="left", padx=(0, 10))

        self.label(
            brand,
            "ApostolicSync",
            14,
            WHITE,
            True,
            BG
        ).pack(side="left")

        # Indicador de conexão
        status_area = tk.Frame(header, bg=BG)
        status_area.pack(side="right", fill="y")

        self.status_dot = tk.Label(
            status_area,
            text="●",
            bg=BG,
            fg=YELLOW,
            font=("Segoe UI", 9)
        )
        self.status_dot.pack(side="left", padx=(0, 7))

        self.status_label = tk.Label(
            status_area,
            text="Conectando...",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 9, "bold")
        )
        self.status_label.pack(side="left")

        # Corpo
        body = tk.Frame(
            self.main_shell,
            bg=BG
        )
        body.pack(fill="both", expand=True)

        # Barra lateral
        self.sidebar = tk.Frame(
            body,
            bg=BG,
            width=220,
            padx=15,
            pady=22,
            highlightbackground=BORDER,
            highlightthickness=1
        )
        self.sidebar.pack(
            side="left",
            fill="y"
        )
        self.sidebar.pack_propagate(False)

        self.nav_buttons = {}

        self.label(
            self.sidebar,
            "MENU PRINCIPAL",
            8,
            MUTED,
            True,
            BG
        ).pack(
            anchor="w",
            padx=12,
            pady=(4, 18)
        )

        self.create_nav_button(
            "home",
            "⌂",
            "Início"
        )

        self.create_nav_button(
            "history",
            "◷",
            "Histórico"
        )

        self.create_nav_button(
            "settings",
            "⚙",
            "Configurações"
        )

        spacer = tk.Frame(
            self.sidebar,
            bg=BG
        )
        spacer.pack(
            fill="both",
            expand=True
        )

        self.add_separator(
            self.sidebar,
            pady=12
        )

        self.label(
            self.sidebar,
            "SISTEMA LOCAL",
            8,
            MUTED,
            True,
            BG
        ).pack(anchor="w", padx=12)

        self.label(
            self.sidebar,
            f"{socket.gethostname()}",
            9,
            WHITE,
            False,
            BG
        ).pack(
            anchor="w",
            padx=12,
            pady=(6, 3)
        )

        self.label(
            self.sidebar,
            "Controle e transmissão",
            8,
            MUTED,
            False,
            BG
        ).pack(anchor="w", padx=12)

        # Área de conteúdo
        self.page_container = tk.Frame(
            body,
            bg=BG
        )
        self.page_container.pack(
            side="left",
            fill="both",
            expand=True
        )

        self.show_page("home")
        self.load_active_service()
        self.start_websocket()

    def create_nav_button(self, key, symbol, text):
        button = tk.Button(
            self.sidebar,
            text=f"  {symbol}     {text}",
            command=lambda: self.show_page(key),
            anchor="w",
            bg=BG,
            fg=MUTED,
            activebackground=BG,
            activeforeground=WHITE,
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
            padx=13,
            pady=15
        )

        button.pack(
            fill="x",
            pady=3
        )

        self.nav_buttons[key] = button

    def show_page(self, page):
        self.current_page = page

        for key, button in self.nav_buttons.items():
            if key == page:
                button.config(
                    bg=BG,
                    fg=GREEN,
                    highlightthickness=1,
                    highlightbackground=GREEN_DARK
                )
            else:
                button.config(
                    bg=BG,
                    fg=MUTED,
                    highlightthickness=0
                )

        for widget in self.page_container.winfo_children():
            widget.destroy()

        if page == "home":
            self.show_home_page()
            self.load_active_service()

        elif page == "history":
            self.show_history_page()

        elif page == "settings":
            self.show_settings_page()

    # ========================================================
    # COMPONENTES VISUAIS
    # ========================================================

    def page_heading(self, parent, title, subtitle):
        self.label(
            parent,
            title,
            23,
            WHITE,
            True,
            BG
        ).pack(anchor="w")

        self.label(
            parent,
            subtitle,
            10,
            MUTED,
            False,
            BG
        ).pack(
            anchor="w",
            pady=(6, 0)
        )

    def section_heading(self, parent, title, subtitle=None):
        self.label(
            parent,
            title,
            13,
            WHITE,
            True,
            BG
        ).pack(anchor="w")

        if subtitle:
            self.label(
                parent,
                subtitle,
                9,
                MUTED,
                False,
                BG
            ).pack(
                anchor="w",
                pady=(4, 0)
            )

    # ========================================================
    # PÁGINA INICIAL
    # ========================================================

    def show_home_page(self):
        content = tk.Frame(
            self.page_container,
            bg=BG,
            padx=34,
            pady=28
        )
        content.pack(
            fill="both",
            expand=True
        )

        self.page_heading(
            content,
            "Visão geral",
            "Controle do culto e acompanhamento das músicas recebidas."
        )

        # Sessão atual
        self.service_frame = self.make_card(
            content,
            22
        )
        self.service_frame.pack(
            fill="x",
            pady=(25, 25)
        )

        service_info = tk.Frame(
            self.service_frame,
            bg=BG
        )
        service_info.pack(
            side="left",
            fill="x",
            expand=True
        )

        self.label(
            service_info,
            "SESSÃO ATUAL",
            9,
            MUTED,
            True,
            BG
        ).pack(anchor="w")

        self.service_status = self.label(
            service_info,
            "Verificando culto...",
            16,
            WHITE,
            True,
            BG
        )
        self.service_status.pack(
            anchor="w",
            pady=(9, 0)
        )

        self.service_button = self.button(
            self.service_frame,
            "Aguarde...",
            lambda: None
        )
        self.service_button.pack(
            side="right",
            padx=(15, 0)
        )

        # Cabeçalho das músicas
        music_header = tk.Frame(
            content,
            bg=BG
        )
        music_header.pack(
            fill="x",
            pady=(0, 13)
        )

        self.label(
            music_header,
            "Músicas recebidas",
            15,
            WHITE,
            True,
            BG
        ).pack(side="left")

        self.song_counter = tk.Label(
            music_header,
            text="0 músicas recebidas",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 9)
        )
        self.song_counter.pack(
            side="right",
            pady=(5, 0)
        )

        # Última música
        latest_card = self.make_card(
            content,
            23
        )
        latest_card.pack(
            fill="x",
            pady=(0, 20)
        )

        self.label(
            latest_card,
            "ÚLTIMA MÚSICA RECEBIDA",
            9,
            GREEN,
            True,
            BG
        ).pack(
            anchor="center",
            pady=(0, 15)
        )

        self.latest_title = tk.Label(
            latest_card,
            text="Aguardando músicas...",
            bg=BG,
            fg=WHITE,
            font=("Segoe UI", 21, "bold"),
            wraplength=850,
            justify="center"
        )
        self.latest_title.pack(fill="x")

        self.latest_author = tk.Label(
            latest_card,
            text="As músicas enviadas aparecerão aqui.",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 10),
            justify="center"
        )
        self.latest_author.pack(
            fill="x",
            pady=(9, 0)
        )

        # Lista
        self.label(
            content,
            "LISTA DE MÚSICAS",
            9,
            MUTED,
            True,
            BG
        ).pack(
            anchor="w",
            pady=(0, 10)
        )

        table_frame = tk.Frame(
            content,
            bg=BG,
            highlightbackground=BORDER,
            highlightthickness=1
        )
        table_frame.pack(
            fill="both",
            expand=True
        )

        scrollbar = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            style="Vertical.TScrollbar"
        )
        scrollbar.pack(
            side="right",
            fill="y"
        )

        self.song_list = ttk.Treeview(
            table_frame,
            columns=(
                "number",
                "title",
                "singer",
                "time"
            ),
            show="headings",
            style="Songs.Treeview",
            yscrollcommand=scrollbar.set
        )

        headings = {
            "number": ("Nº", 60),
            "title": ("MÚSICA", 400),
            "singer": ("AUTOR", 220),
            "time": ("HORÁRIO", 125)
        }

        for column, (heading, width) in headings.items():
            self.song_list.heading(
                column,
                text=heading,
                anchor="center"
            )

            self.song_list.column(
                column,
                width=width,
                minwidth=65,
                anchor="center",
                stretch=column in ("title", "singer")
            )

        self.song_list.pack(
            side="left",
            fill="both",
            expand=True,
            padx=8,
            pady=8
        )

        scrollbar.config(
            command=self.song_list.yview
        )

        self.song_list.tag_configure(
            "even",
            background=BG,
            foreground=WHITE
        )

        self.song_list.tag_configure(
            "odd",
            background=BG,
            foreground=WHITE
        )

        # Rodapé
        footer = tk.Frame(
            content,
            bg=BG
        )
        footer.pack(
            fill="x",
            pady=(15, 0)
        )

        self.label(
            footer,
            "●  Recebimento de músicas em tempo real",
            9,
            MUTED,
            False,
            BG
        ).pack(side="left")

        self.button(
            footer,
            "Desconectar",
            self.disconnect,
            BG,
            MUTED
        ).pack(side="right")

    # ========================================================
    # HISTÓRICO DE CULTOS
    # ========================================================

    def show_history_page(self):
        content = tk.Frame(
            self.page_container,
            bg=BG,
            padx=34,
            pady=28
        )
        content.pack(
            fill="both",
            expand=True
        )

        header = tk.Frame(
            content,
            bg=BG
        )
        header.pack(
            fill="x",
            pady=(0, 24)
        )

        title_area = tk.Frame(
            header,
            bg=BG
        )
        title_area.pack(side="left")

        self.page_heading(
            title_area,
            "Histórico de cultos",
            "Consulte os registros e as músicas de cultos anteriores."
        )

        self.button(
            header,
            "Abrir pasta de registros",
            self.open_logs_folder,
            BG,
            WHITE
        ).pack(
            side="right",
            pady=5
        )

        area = tk.Frame(
            content,
            bg=BG
        )
        area.pack(
            fill="both",
            expand=True
        )

        # Lista de registros
        left = self.make_card(
            area,
            16
        )
        left.pack(
            side="left",
            fill="y",
            padx=(0, 15)
        )
        left.configure(width=270)
        left.pack_propagate(False)

        self.label(
            left,
            "REGISTROS DISPONÍVEIS",
            9,
            MUTED,
            True,
            BG
        ).pack(
            anchor="w",
            pady=(0, 15)
        )

        list_container = tk.Frame(
            left,
            bg=BG
        )
        list_container.pack(
            fill="both",
            expand=True
        )

        self.history_list = tk.Listbox(
            list_container,
            bg=BG,
            fg=WHITE,
            selectbackground=GREEN_DARK,
            selectforeground=WHITE,
            activestyle="none",
            relief="flat",
            borderwidth=0,
            font=("Segoe UI", 9),
            highlightthickness=0
        )
        self.history_list.pack(
            fill="both",
            expand=True
        )

        self.history_list.bind(
            "<<ListboxSelect>>",
            self.on_history_select
        )

        self.history_files = []

        self.button(
            left,
            "Atualizar lista",
            self.refresh_history,
            BG,
            WHITE
        ).pack(
            fill="x",
            pady=(15, 0)
        )

        # Visualizador
        right = self.make_card(
            area,
            20
        )
        right.pack(
            side="left",
            fill="both",
            expand=True
        )

        self.history_title = self.label(
            right,
            "Selecione um culto",
            16,
            WHITE,
            True,
            BG
        )
        self.history_title.pack(
            anchor="w",
            pady=(0, 16)
        )

        self.add_separator(
            right,
            pady=(0, 15)
        )

        text_frame = tk.Frame(
            right,
            bg=BG
        )
        text_frame.pack(
            fill="both",
            expand=True
        )

        text_scroll = ttk.Scrollbar(
            text_frame,
            orient="vertical",
            style="Vertical.TScrollbar"
        )
        text_scroll.pack(
            side="right",
            fill="y"
        )

        self.history_text = tk.Text(
            text_frame,
            bg=BG,
            fg="#E5E5E5",
            insertbackground=WHITE,
            font=("Consolas", 10),
            relief="flat",
            borderwidth=0,
            padx=18,
            pady=18,
            wrap="word",
            yscrollcommand=text_scroll.set,
            state="disabled",
            highlightthickness=0
        )
        self.history_text.pack(
            side="left",
            fill="both",
            expand=True
        )

        text_scroll.config(
            command=self.history_text.yview
        )

        self.refresh_history()

    def refresh_history(self):
        self.history_list.delete(
            0,
            tk.END
        )
        self.history_files = []

        os.makedirs(
            LOGS_DIR,
            exist_ok=True
        )

        try:
            files = [
                name for name in os.listdir(LOGS_DIR)
                if name.lower().endswith(".txt")
            ]

            files.sort(reverse=True)

            for filename in files:
                path = os.path.join(
                    LOGS_DIR,
                    filename
                )

                self.history_files.append(path)
                self.history_list.insert(
                    tk.END,
                    filename
                )

            if not files:
                self.history_title.config(
                    text="Nenhum registro encontrado"
                )

                self.set_history_text(
                    "Os arquivos TXT dos cultos encerrados "
                    "aparecerão aqui."
                )

        except OSError as error:
            messagebox.showerror(
                "Erro ao abrir histórico",
                str(error)
            )

    def on_history_select(self, event=None):
        selection = self.history_list.curselection()

        if not selection:
            return

        index = selection[0]
        path = self.history_files[index]

        try:
            with open(
                path,
                "r",
                encoding="utf-8"
            ) as file:
                content = file.read()

            self.history_title.config(
                text=os.path.basename(path)
            )

            self.set_history_text(content)

        except (OSError, UnicodeError) as error:
            messagebox.showerror(
                "Erro ao ler registro",
                str(error)
            )

    def set_history_text(self, content):
        self.history_text.config(
            state="normal"
        )

        self.history_text.delete(
            "1.0",
            tk.END
        )

        self.history_text.insert(
            "1.0",
            content
        )

        self.history_text.config(
            state="disabled"
        )

    def open_logs_folder(self):
        os.makedirs(
            LOGS_DIR,
            exist_ok=True
        )

        try:
            os.startfile(LOGS_DIR)

        except OSError as error:
            messagebox.showerror(
                "Erro ao abrir pasta",
                str(error)
            )

    # ========================================================
    # CONFIGURAÇÕES
    # ========================================================

   
        
    def show_settings_page(self):
        # Área com rolagem vertical
        scroll_container = tk.Frame(
            self.page_container,
            bg=BG
        )
        scroll_container.pack(
            fill="both",
            expand=True
        )

        canvas = tk.Canvas(
            scroll_container,
            bg=BG,
            highlightthickness=0,
            borderwidth=0
        )
        canvas.pack(
            side="left",
            fill="both",
            expand=True
        )

        scrollbar = ttk.Scrollbar(
            scroll_container,
            orient="vertical",
            command=canvas.yview,
            style="Vertical.TScrollbar"
        )
        scrollbar.pack(
            side="right",
            fill="y"
        )

        canvas.configure(
            yscrollcommand=scrollbar.set
        )

        content = tk.Frame(
            canvas,
            bg=BG,
            padx=34,
            pady=28
        )

        content_window = canvas.create_window(
            (0, 0),
            window=content,
            anchor="nw"
        )

        def update_scroll_region(event=None):
            canvas.configure(
                scrollregion=canvas.bbox("all")
            )

        def resize_content(event):
            canvas.itemconfigure(
                content_window,
                width=event.width
            )

        content.bind(
            "<Configure>",
            update_scroll_region
        )

        canvas.bind(
            "<Configure>",
            resize_content
        )

        def mouse_scroll(event):
            canvas.yview_scroll(
                int(-1 * (event.delta / 120)),
                "units"
            )

        canvas.bind("<Enter>", lambda event: canvas.bind_all("<MouseWheel>", mouse_scroll))
        canvas.bind("<Leave>", lambda event: canvas.unbind_all("<MouseWheel>"))

        self.page_heading(
            content,
            "Configurações",
            "Gerencie o endereço de conexão e consulte a rede local."
        )

        # Endereço de conexão
        connection = self.make_card(
            content,
            22
        )
        connection.pack(
            fill="x",
            pady=(25, 17)
        )

        self.label(
            connection,
            "CONEXÃO COM O SERVIDOR",
            9,
            GREEN,
            True,
            BG
        ).pack(
            anchor="w",
            pady=(0, 17)
        )

        self.label(
            connection,
            "Endereço utilizado pelo Desktop",
            10,
            MUTED,
            False,
            BG
        ).pack(anchor="w")

        self.settings_url = tk.Entry(
            connection,
            font=("Segoe UI", 11),
            bg=BG,
            fg=WHITE,
            insertbackground=WHITE,
            relief="flat",
            borderwidth=0,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=GREEN
        )

        self.settings_url.pack(
            fill="x",
            ipady=12,
            pady=(8, 16)
        )

        self.settings_url.insert(
            0,
            self.server_url
        )

        self.button(
            connection,
            "Aplicar endereço e reconectar",
            self.apply_server_address,
            GREEN,
            BG,
            border=GREEN
        ).pack(anchor="w")

        # Rede local
        network = self.make_card(
            content,
            22
        )
        network.pack(
            fill="x",
            pady=(0, 17)
        )

        self.label(
            network,
            "REDE LOCAL",
            9,
            GREEN,
            True,
            BG
        ).pack(
            anchor="w",
            pady=(0, 17)
        )

        self.local_ip = self.get_local_ip()
        self.server_port = self.get_server_port()

        self.label(
            network,
            "Endereço IP deste computador",
            10,
            MUTED,
            False,
            BG
        ).pack(anchor="w")

        ip_row = tk.Frame(
            network,
            bg=BG
        )
        ip_row.pack(
            fill="x",
            pady=(7, 17)
        )

        self.ip_value = self.label(
            ip_row,
            self.local_ip,
            17,
            WHITE,
            True,
            BG
        )
        self.ip_value.pack(side="left")

        self.button(
            ip_row,
            "Copiar endereço",
            lambda: self.copy_text(
                f"http://{self.local_ip}:{self.server_port}"
            ),
            BG,
            WHITE
        ).pack(side="right")

        self.label(
            network,
            "Endereço para conectar celulares e tablets",
            10,
            MUTED,
            False,
            BG
        ).pack(anchor="w")

        self.address_value = self.label(
            network,
            f"http://{self.local_ip}:{self.server_port}",
            13,
            GREEN,
            True,
            BG
        )
        self.address_value.pack(
            anchor="w",
            pady=(7, 0)
        )

        # Porta
        port_card = self.make_card(
            content,
            22
        )
        port_card.pack(fill="x")

        self.label(
            port_card,
            "PORTA DO SERVIDOR",
            9,
            GREEN,
            True,
            BG
        ).pack(
            anchor="w",
            pady=(0, 10)
        )

        self.label(
            port_card,
            f"Porta detectada no endereço atual: {self.server_port}",
            11,
            WHITE,
            False,
            BG
        ).pack(anchor="w")

        self.label(
            port_card,
            "A porta exibida deve ser a mesma configurada na inicialização "
            "do servidor. Alterá-la aqui não modifica o Uvicorn.",
            9,
            MUTED,
            False,
            BG
        ).pack(
            anchor="w",
            pady=(9, 0)
        )

    def copy_text(self, value):
        self.root.clipboard_clear()
        self.root.clipboard_append(value)
        self.root.update()

        messagebox.showinfo(
            "ApostolicSync",
            "Endereço copiado."
        )

    def apply_server_address(self):
        try:
            new_url = self.normalize_url(
                self.settings_url.get()
            )

        except Exception as error:
            messagebox.showerror(
                "Endereço inválido",
                str(error)
            )
            return

        self.server_url = new_url

        self.cancel_reconnect()
        self.ws_generation += 1

        if self.ws:
            old_ws = self.ws
            self.ws = None
            old_ws.close()

        self.status_label.config(
            text="Verificando novo endereço...",
            fg=YELLOW
        )
        self.status_dot.config(fg=YELLOW)

        threading.Thread(
            target=self.verify_server,
            daemon=True
        ).start()

    # ========================================================
    # WEBSOCKET E RECONEXÃO
    # ========================================================

    def start_websocket(self):
        if not self.connected:
            return

        if self.ws is not None:
            return

        self.ws_generation += 1
        generation = self.ws_generation

        websocket_url = self.server_url.replace(
            "https://",
            "wss://"
        ).replace(
            "http://",
            "ws://"
        ) + "/ws"

        ws = websocket.WebSocketApp(
            websocket_url,

            on_open=lambda socket: self.events.put(
                ("ws_open", generation)
            ),

            on_message=lambda socket, msg: self.events.put(
                ("ws_message", (generation, msg))
            ),

            on_error=lambda socket, error: self.events.put(
                ("ws_error", (generation, str(error)))
            ),

            on_close=lambda socket, code, reason: self.events.put(
                ("ws_close", generation)
            )
        )

        self.ws = ws

        threading.Thread(
            target=ws.run_forever,
            kwargs={
                "ping_interval": 25,
                "ping_timeout": 10
            },
            daemon=True
        ).start()

    def schedule_reconnect(self):
        if not self.connected:
            return

        if self.reconnect_after_id is not None:
            return

        index = min(
            self.reconnect_attempt,
            len(self.reconnect_delays) - 1
        )

        delay = self.reconnect_delays[index]
        self.reconnect_attempt += 1

        self.status_label.config(
            text=f"Reconectando em {delay}s...",
            fg=YELLOW
        )
        self.status_dot.config(fg=YELLOW)

        self.reconnect_after_id = self.root.after(
            delay * 1000,
            self.reconnect_websocket
        )

    def reconnect_websocket(self):
        self.reconnect_after_id = None

        if not self.connected:
            return

        self.status_label.config(
            text="Tentando reconectar...",
            fg=YELLOW
        )

        self.start_websocket()

    def cancel_reconnect(self):
        if self.reconnect_after_id is not None:
            try:
                self.root.after_cancel(
                    self.reconnect_after_id
                )
            except tk.TclError:
                pass

            self.reconnect_after_id = None

    # ========================================================
    # CULTOS
    # ========================================================

    def load_active_service(self):
        def worker():
            try:
                data = self.http_request(
                    "/services/active"
                )

                self.events.put(
                    ("active_service", data)
                )

            except Exception as error:
                self.events.put(
                    ("dashboard_error", str(error))
                )

        threading.Thread(
            target=worker,
            daemon=True
        ).start()

    def load_service_songs(self, service_id):
        if service_id is None:
            return

        def worker():
            try:
                songs = self.http_request(
                    f"/services/{service_id}/songs"
                )

                self.events.put(
                    ("service_songs", (service_id, songs))
                )

            except Exception as error:
                self.events.put(
                    ("dashboard_error", str(error))
                )

        threading.Thread(
            target=worker,
            daemon=True
        ).start()

    def open_service(self):
        self.service_button.config(
            state="disabled",
            text="Abrindo..."
        )

        def worker():
            try:
                result = self.http_request(
                    "/services/open",
                    method="POST"
                )

                self.events.put(
                    ("service_action_success", result)
                )

            except Exception as error:
                self.events.put(
                    ("service_action_error", str(error))
                )

        threading.Thread(
            target=worker,
            daemon=True
        ).start()

    def close_service(self):
        if self.service_id is None:
            return

        confirmed = messagebox.askyesno(
            "Encerrar culto",
            "Tem certeza de que deseja encerrar este culto?\n\n"
            "Após o encerramento, não será possível enviar "
            "novas músicas para esta sessão."
        )

        if not confirmed:
            return

        service_id = self.service_id

        self.service_button.config(
            state="disabled",
            text="Encerrando..."
        )

        def worker():
            try:
                result = self.http_request(
                    f"/services/{service_id}/close",
                    method="POST"
                )

                self.events.put(
                    ("service_action_success", result)
                )

            except Exception as error:
                self.events.put(
                    ("service_action_error", str(error))
                )

        threading.Thread(
            target=worker,
            daemon=True
        ).start()

    def update_service_ui(self, data):
        if not hasattr(self, "service_status"):
            return

        if data.get("active"):
            service = data.get("service", {})
            self.service_id = service.get("id")

            date = self.format_date(
                service.get("date", "")
            )

            start_time = self.format_time(
                service.get("start_time", "")
            )

            self.service_status.config(
                text=f"CULTO ATIVO  •  {date}  •  {start_time}",
                fg=GREEN
            )

            self.service_button.config(
                text="Encerrar culto",
                state="normal",
                bg=RED,
                fg=WHITE,
                activebackground="#C94B4B",
                command=self.close_service
            )

            self.load_service_songs(
                self.service_id
            )

        else:
            self.service_id = None
            self.song_count = 0

            self.service_status.config(
                text="Nenhum culto ativo",
                fg=MUTED
            )

            self.service_button.config(
                text="Abrir culto",
                state="normal",
                bg=GREEN,
                fg=BG,
                activebackground="#65AD67",
                command=self.open_service
            )

            self.song_list.delete(
                *self.song_list.get_children()
            )

            self.latest_title.config(
                text="Aguardando abertura do culto..."
            )

            self.latest_author.config(
                text="As músicas aparecerão aqui."
            )

            self.update_song_counter()

    # ========================================================
    # EXIBIÇÃO DE MÚSICAS
    # ========================================================

    def format_song_title(
        self,
        title,
        second_title=None,
        is_medley=False
    ):
        title = title or "Música sem título"

        if is_medley and second_title:
            return f"{title} + {second_title}"

        return title

    def update_song_counter(self):
        if not hasattr(self, "song_counter"):
            return

        self.song_counter.config(
            text=(
                f"{self.song_count} "
                f"{'música recebida' if self.song_count == 1 else 'músicas recebidas'}"
            )
        )

    def update_latest_song(
        self,
        title,
        singer,
        sent_at="",
        second_title=None,
        is_medley=False
    ):
        display_title = self.format_song_title(
            title,
            second_title,
            is_medley
        )

        singer = singer or "Autor não informado"
        display_time = self.format_datetime(sent_at)

        self.latest_title.config(
            text=display_title
        )

        self.latest_author.config(
            text=f"Autor: {singer}\nRecebida em {display_time}"
        )

    def add_song(
        self,
        title,
        singer,
        sent_at="",
        second_title=None,
        is_medley=False
    ):
        if not hasattr(self, "song_list"):
            return

        display_title = self.format_song_title(
            title,
            second_title,
            is_medley
        )

        singer = singer or "Autor não informado"

        self.update_latest_song(
            title,
            singer,
            sent_at,
            second_title,
            is_medley
        )

        self.song_count += 1

        self.song_list.insert(
            "",
            0,
            values=(
                self.song_count,
                display_title,
                singer,
                self.format_time(sent_at)
            )
        )

        self.update_song_counter()

    def load_songs_into_table(self, songs):
        if not hasattr(self, "song_list"):
            return

        self.song_list.delete(
            *self.song_list.get_children()
        )

        self.song_count = 0

        if not isinstance(songs, list):
            self.update_song_counter()
            return

        for index, song in enumerate(songs):
            display_title = self.format_song_title(
                song.get("title", ""),
                song.get("second_title"),
                song.get("is_medley", False)
            )

            singer = (
                song.get("singer", "")
                or "Autor não informado"
            )

            sent_at = song.get("sent_at", "")
            number = len(songs) - index

            self.song_list.insert(
                "",
                "end",
                values=(
                    number,
                    display_title,
                    singer,
                    self.format_time(sent_at)
                )
            )

        self.song_count = len(songs)

        if songs:
            latest = songs[0]

            self.update_latest_song(
                latest.get("title", ""),
                latest.get("singer", ""),
                latest.get("sent_at", ""),
                latest.get("second_title"),
                latest.get("is_medley", False)
            )

        else:
            self.latest_title.config(
                text="Aguardando músicas..."
            )

            self.latest_author.config(
                text="As músicas enviadas aparecerão aqui."
            )

        self.update_song_counter()

    # ========================================================
    # EVENTOS
    # ========================================================

    def process_events(self):
        while not self.events.empty():
            event, data = self.events.get()

            if event == "server_ok":
                self.connected = True
                self.reconnect_attempt = 0
                self.show_dashboard()

            elif event == "server_error":
                if hasattr(self, "connect_button"):
                    self.connect_button.config(
                        state="normal",
                        text="Conectar ao servidor"
                    )

                if hasattr(self, "connection_status"):
                    self.connection_status.config(
                        text="Não foi possível conectar ao servidor."
                    )

                if hasattr(self, "status_label"):
                    self.status_label.config(
                        text="Servidor indisponível",
                        fg=RED
                    )
                    self.status_dot.config(fg=RED)

                messagebox.showerror(
                    "Falha na conexão",
                    data
                )

            elif event == "ws_open":
                generation = data

                if generation == self.ws_generation:
                    self.reconnect_attempt = 0

                    self.status_label.config(
                        text="Conectado em tempo real",
                        fg=GREEN
                    )
                    self.status_dot.config(
                        fg=GREEN
                    )

                    self.load_active_service()

            elif event == "ws_error":
                generation, error = data

                if generation == self.ws_generation:
                    self.status_label.config(
                        text="Conexão instável",
                        fg=YELLOW
                    )
                    self.status_dot.config(
                        fg=YELLOW
                    )

            elif event == "ws_close":
                generation = data

                if generation == self.ws_generation:
                    self.ws = None
                    self.schedule_reconnect()

            elif event == "active_service":
                self.update_service_ui(data)

            elif event == "service_songs":
                service_id, songs = data

                if service_id == self.service_id:
                    self.load_songs_into_table(songs)

            elif event == "ws_message":
                generation, raw_message = data

                if generation != self.ws_generation:
                    continue

                try:
                    message = json.loads(raw_message)
                    event_type = message.get("type")

                    if event_type == "song_registered":
                        if message.get("service_id") == self.service_id:
                            self.add_song(
                                message.get("title", ""),
                                message.get("singer", ""),
                                message.get("sent_at", ""),
                                message.get("second_title"),
                                message.get("is_medley", False)
                            )

                    elif event_type in (
                        "service_opened",
                        "service_closed"
                    ):
                        self.load_active_service()

                except (
                    json.JSONDecodeError,
                    TypeError
                ):
                    pass

            elif event == "service_action_success":
                messagebox.showinfo(
                    "ApostolicSync",
                    data.get(
                        "message",
                        "Operação realizada com sucesso."
                    )
                )

                self.load_active_service()

            elif event == "service_action_error":
                self.load_active_service()

                messagebox.showerror(
                    "Erro na operação",
                    data
                )

            elif event == "dashboard_error":
                if hasattr(self, "status_label"):
                    self.status_label.config(
                        text="Erro ao atualizar dados",
                        fg=RED
                    )
                    self.status_dot.config(
                        fg=RED
                    )

        self.root.after(
            150,
            self.process_events
        )

    # ========================================================
    # DESCONEXÃO
    # ========================================================

    def disconnect(self):
        self.connected = False
        self.cancel_reconnect()
        self.ws_generation += 1

        if self.ws:
            old_ws = self.ws
            self.ws = None
            old_ws.close()

        self.show_connection_screen()

    def close_app(self):
        self.connected = False
        self.cancel_reconnect()
        self.ws_generation += 1

        if self.ws:
            self.ws.close()
            self.ws = None

        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = ApostolicSyncDesktop(root)
    root.mainloop()