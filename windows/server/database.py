import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATABASE_PATH = DATA_DIR / "church.db"


def get_connection():
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def initialize_database():
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS services (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL DEFAULT 'Culto',
                date TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS songs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                service_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                singer TEXT NOT NULL DEFAULT '',
                sent_at TEXT NOT NULL,
                second_title TEXT,
                is_medley INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (service_id)
                    REFERENCES services(id)
            )
        """)

        service_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(services)"
            ).fetchall()
        }

        if "name" not in service_columns:
            connection.execute("""
                ALTER TABLE services
                ADD COLUMN name TEXT NOT NULL DEFAULT 'Culto'
            """)

        song_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(songs)"
            ).fetchall()
        }

        if "second_title" not in song_columns:
            connection.execute("""
                ALTER TABLE songs
                ADD COLUMN second_title TEXT
            """)

        if "is_medley" not in song_columns:
            connection.execute("""
                ALTER TABLE songs
                ADD COLUMN is_medley INTEGER NOT NULL DEFAULT 0
            """)

        connection.commit()


def clear_history():
    """
    Apaga músicas e cultos em uma única transação.
    Não permite a limpeza enquanto houver culto ativo.
    Reinicia os IDs das duas tabelas.
    """
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")

        active = connection.execute("""
            SELECT id
            FROM services
            WHERE end_time IS NULL
            LIMIT 1
        """).fetchone()

        if active:
            raise RuntimeError(
                "Encerre o culto ativo antes de limpar o histórico."
            )

        deleted_songs = connection.execute(
            "SELECT COUNT(*) FROM songs"
        ).fetchone()[0]

        deleted_services = connection.execute(
            "SELECT COUNT(*) FROM services"
        ).fetchone()[0]

        connection.execute("DELETE FROM songs")
        connection.execute("DELETE FROM services")

        connection.execute("""
            DELETE FROM sqlite_sequence
            WHERE name IN ('songs', 'services')
        """)

        connection.commit()

    return {
        "deleted_services": deleted_services,
        "deleted_songs": deleted_songs
    }
