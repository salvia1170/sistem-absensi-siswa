"""Database connection and schema setup for the student attendance app."""

import sqlite3
from contextlib import closing
from pathlib import Path


DB_PATH = Path(__file__).resolve().with_name("absensi.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS kelas (
    id_kelas INTEGER PRIMARY KEY AUTOINCREMENT,
    nama_kelas TEXT NOT NULL UNIQUE,
    tingkat TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS siswa (
    nis TEXT PRIMARY KEY,
    nama_siswa TEXT NOT NULL,
    jenis_kelamin TEXT,
    id_kelas INTEGER NOT NULL,
    FOREIGN KEY (id_kelas) REFERENCES kelas (id_kelas)
);

CREATE TABLE IF NOT EXISTS guru (
    id_guru INTEGER PRIMARY KEY AUTOINCREMENT,
    nama_guru TEXT NOT NULL,
    nip TEXT UNIQUE
);

CREATE TABLE IF NOT EXISTS absensi (
    id_absensi INTEGER PRIMARY KEY AUTOINCREMENT,
    nis TEXT NOT NULL,
    tanggal TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('Hadir', 'Sakit', 'Izin', 'Alpa', 'Terlambat')
    ),
    keterangan TEXT,
    FOREIGN KEY (nis) REFERENCES siswa (nis),
    UNIQUE (nis, tanggal)
);
"""


def get_connection(db_path: str | Path = DB_PATH) -> sqlite3.Connection:
    """Open a database connection with row access and foreign keys enabled."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database(db_path: str | Path = DB_PATH) -> None:
    """Create the application's tables without replacing existing data."""
    with closing(get_connection(db_path)) as connection:
        connection.executescript(f"BEGIN;\n{SCHEMA}\nCOMMIT;")


if __name__ == "__main__":
    initialize_database()
    print(f"Database siap: {DB_PATH}")
