import json
import sqlite3
from pathlib import Path
from datetime import datetime

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from database import get_connection, initialize_database


# ============================================================
# CONFIGURAÇÃO
# ============================================================

app = FastAPI(title="ApostolicSync")

BASE_DIR = Path(__file__).resolve().parent.parent
LOGS_DIR = BASE_DIR / "logs"

initialize_database()


# ============================================================
# WEBSOCKET
# ============================================================

class ConnectionManager:

    def __init__(self):
        self.active_connections = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        disconnected = []

        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                disconnected.append(connection)

        for connection in disconnected:
            self.disconnect(connection)


manager = ConnectionManager()


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)

    try:
        await websocket.send_json({
            "type": "connected",
            "message": "Conectado ao ApostolicSync"
        })

        while True:
            await websocket.receive_text()

    except WebSocketDisconnect:
        manager.disconnect(websocket)

    except Exception:
        manager.disconnect(websocket)


# ============================================================
# MODELO DE ENVIO DE MÚSICA
# ============================================================

class SongRequest(BaseModel):
    service_id: int
    title: str
    singer: str = ""
    second_title: str | None = None
    is_medley: bool = False


# ============================================================
# GERAÇÃO DO TXT DO CULTO
# ============================================================

def generate_service_txt(service_id: int):
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    with get_connection() as connection:
        service = connection.execute(
            """
            SELECT *
            FROM services
            WHERE id = ?
            """,
            (service_id,)
        ).fetchone()

        if not service:
            return

        songs = connection.execute(
            """
            SELECT *
            FROM songs
            WHERE service_id = ?
            ORDER BY id ASC
            """,
            (service_id,)
        ).fetchall()

    filename = (
        f"culto_{service_id}_{service['date']}.txt"
    )

    filepath = LOGS_DIR / filename

    with open(filepath, "w", encoding="utf-8") as file:
        file.write("APOSTOLICSYNC\n")
        file.write("REGISTRO DO CULTO\n")
        file.write("=" * 45 + "\n\n")

        file.write(f"Culto: {service_id}\n")
        file.write(f"Data: {service['date']}\n")
        file.write(f"Início: {service['start_time']}\n")
        file.write(
            f"Encerramento: {service['end_time'] or 'Não informado'}\n"
        )

        file.write("\n")
        file.write("=" * 45 + "\n")
        file.write("MÚSICAS RECEBIDAS\n")
        file.write("=" * 45 + "\n\n")

        for index, song in enumerate(songs, start=1):
            file.write(f"{index}. ")

            if song["is_medley"]:
                file.write(
                    f"{song['title']} + {song['second_title']}\n"
                )
                file.write("   Tipo: Medley\n")
            else:
                file.write(f"{song['title']}\n")

            singer = song["singer"] or "Não informado"

            file.write(f"   Autor: {singer}\n")
            file.write(
                f"   Horário: {song['sent_at']}\n\n"
            )

    return str(filepath)


# ============================================================
# UTILITÁRIOS
# ============================================================

def row_to_dict(row):
    return dict(row) if row else None


# ============================================================
# STATUS DO SERVIDOR
# ============================================================

@app.get("/")
def root():
    return {
        "app": "ApostolicSync",
        "status": "Servidor funcionando",
        "websocket": "/ws",
        "connected_devices": len(manager.active_connections)
    }


# ============================================================
# ABRIR CULTO
# ============================================================

@app.post("/services/open")
async def open_service():
    now = datetime.now()

    service_date = now.strftime("%Y-%m-%d")
    start_time = now.strftime("%H:%M:%S")

    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")

        active = connection.execute(
            """
            SELECT id
            FROM services
            WHERE end_time IS NULL
            LIMIT 1
            """
        ).fetchone()

        if active:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": "Já existe um culto ativo",
                    "service_id": active["id"]
                }
            )

        cursor = connection.execute(
            """
            INSERT INTO services (
                date,
                start_time,
                end_time
            )
            VALUES (?, ?, NULL)
            """,
            (service_date, start_time)
        )

        service_id = cursor.lastrowid
        connection.commit()

    result = {
        "message": "Culto aberto com sucesso",
        "service_id": service_id,
        "date": service_date,
        "start_time": start_time
    }

    await manager.broadcast({
        "type": "service_opened",
        "service_id": service_id,
        "date": service_date,
        "start_time": start_time
    })

    return result


# ============================================================
# ENCERRAR CULTO
# ============================================================

@app.post("/services/{service_id}/close")
async def close_service(service_id: int):
    end_time = datetime.now().strftime("%H:%M:%S")

    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")

        service = connection.execute(
            """
            SELECT *
            FROM services
            WHERE id = ?
            """,
            (service_id,)
        ).fetchone()

        if not service:
            raise HTTPException(
                status_code=404,
                detail="Culto não encontrado"
            )

        if service["end_time"] is not None:
            raise HTTPException(
                status_code=409,
                detail="Este culto já foi encerrado"
            )

        connection.execute(
            """
            UPDATE services
            SET end_time = ?
            WHERE id = ?
            """,
            (end_time, service_id)
        )

        connection.commit()

    generate_service_txt(service_id)

    await manager.broadcast({
        "type": "service_closed",
        "service_id": service_id,
        "end_time": end_time
    })

    return {
        "message": "Culto encerrado com sucesso",
        "service_id": service_id,
        "end_time": end_time
    }


# ============================================================
# HISTÓRICO DE CULTOS
# ============================================================

@app.get("/services")
def list_services():
    with get_connection() as connection:
        services = connection.execute(
            """
            SELECT
                services.*,
                COUNT(songs.id) AS song_count
            FROM services
            LEFT JOIN songs
                ON songs.service_id = services.id
            GROUP BY services.id
            ORDER BY services.id DESC
            """
        ).fetchall()

    return [dict(service) for service in services]


# ============================================================
# CULTO ATIVO
# ============================================================

@app.get("/services/active")
def get_active_service():
    with get_connection() as connection:
        service = connection.execute(
            """
            SELECT *
            FROM services
            WHERE end_time IS NULL
            ORDER BY id DESC
            LIMIT 1
            """
        ).fetchone()

    if not service:
        return {
            "active": False,
            "service": None
        }

    return {
        "active": True,
        "service": dict(service)
    }


# ============================================================
# RECEBER MÚSICA
# ============================================================

@app.post("/songs")
async def register_song(song: SongRequest):

    title = song.title.strip()
    singer = song.singer.strip()
    second_title = (
        song.second_title.strip()
        if song.second_title
        else None
    )

    if not title:
        raise HTTPException(
            status_code=422,
            detail="Informe a primeira música ou trecho"
        )

    if song.is_medley and not second_title:
        raise HTTPException(
            status_code=422,
            detail="Informe a segunda música ou trecho do medley"
        )

    if not song.is_medley:
        second_title = None

    sent_at = datetime.now().isoformat(timespec="seconds")

    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")

        service = connection.execute(
            """
            SELECT id, end_time
            FROM services
            WHERE id = ?
            """,
            (song.service_id,)
        ).fetchone()

        if not service:
            raise HTTPException(
                status_code=404,
                detail="Culto não encontrado"
            )

        if service["end_time"] is not None:
            raise HTTPException(
                status_code=409,
                detail="Não é possível adicionar músicas a um culto encerrado"
            )

        cursor = connection.execute(
            """
            INSERT INTO songs (
                service_id,
                title,
                singer,
                sent_at,
                second_title,
                is_medley
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                song.service_id,
                title,
                singer,
                sent_at,
                second_title,
                int(song.is_medley)
            )
        )

        song_id = cursor.lastrowid
        connection.commit()

    result = {
        "message": "Música registrada com sucesso",
        "song_id": song_id,
        "service_id": song.service_id,
        "title": title,
        "singer": singer,
        "second_title": second_title,
        "is_medley": song.is_medley,
        "sent_at": sent_at
    }

    await manager.broadcast({
        "type": "song_registered",
        **result
    })

    return result


# ============================================================
# LISTAR MÚSICAS DE UM CULTO
# ============================================================

@app.get("/services/{service_id}/songs")
def list_service_songs(service_id: int):
    with get_connection() as connection:
        service = connection.execute(
            """
            SELECT id
            FROM services
            WHERE id = ?
            """,
            (service_id,)
        ).fetchone()

        if not service:
            raise HTTPException(
                status_code=404,
                detail="Culto não encontrado"
            )

        songs = connection.execute(
            """
            SELECT *
            FROM songs
            WHERE service_id = ?
            ORDER BY id DESC
            """,
            (service_id,)
        ).fetchall()

    return [dict(song) for song in songs]


# ============================================================
# ÚLTIMA MÚSICA DE UM CULTO
# ============================================================

@app.get("/services/{service_id}/latest-song")
def get_latest_song(service_id: int):
    with get_connection() as connection:
        song = connection.execute(
            """
            SELECT *
            FROM songs
            WHERE service_id = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (service_id,)
        ).fetchone()

    if not song:
        return {
            "song": None
        }

    return {
        "song": dict(song)
    }
