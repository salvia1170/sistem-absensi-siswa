"""CRUD operations for school classes."""

import sqlite3
from contextlib import closing
from pathlib import Path

from database import DB_PATH, get_connection


def tambah_kelas(
    nama_kelas: str, tingkat: str, db_path: str | Path = DB_PATH
) -> int:
    """Add a class and return its generated ID."""
    nama_kelas = nama_kelas.strip()
    tingkat = tingkat.strip()
    if not nama_kelas or not tingkat:
        raise ValueError("Nama kelas dan tingkat wajib diisi.")

    try:
        with closing(get_connection(db_path)) as connection:
            with connection:
                cursor = connection.execute(
                    "INSERT INTO kelas (nama_kelas, tingkat) VALUES (?, ?)",
                    (nama_kelas, tingkat),
                )
                return cursor.lastrowid
    except sqlite3.IntegrityError as error:
        if "kelas.nama_kelas" in str(error):
            raise ValueError("Nama kelas tersebut sudah digunakan.") from error
        raise


def daftar_kelas(db_path: str | Path = DB_PATH) -> list[dict]:
    """Return all classes ordered by level and name."""
    with closing(get_connection(db_path)) as connection:
        rows = connection.execute(
            """
            SELECT id_kelas, nama_kelas, tingkat
            FROM kelas
            ORDER BY tingkat, nama_kelas
            """
        ).fetchall()
    return [dict(row) for row in rows]


def ambil_kelas(id_kelas: int, db_path: str | Path = DB_PATH) -> dict | None:
    """Return one class, or None if its ID does not exist."""
    with closing(get_connection(db_path)) as connection:
        row = connection.execute(
            """
            SELECT id_kelas, nama_kelas, tingkat
            FROM kelas
            WHERE id_kelas = ?
            """,
            (id_kelas,),
        ).fetchone()
    return dict(row) if row else None


def ubah_kelas(
    id_kelas: int,
    nama_kelas: str,
    tingkat: str,
    db_path: str | Path = DB_PATH,
) -> None:
    """Update a class; raise LookupError if the ID does not exist."""
    nama_kelas = nama_kelas.strip()
    tingkat = tingkat.strip()
    if not nama_kelas or not tingkat:
        raise ValueError("Nama kelas dan tingkat wajib diisi.")

    try:
        with closing(get_connection(db_path)) as connection:
            with connection:
                cursor = connection.execute(
                    """
                    UPDATE kelas
                    SET nama_kelas = ?, tingkat = ?
                    WHERE id_kelas = ?
                    """,
                    (nama_kelas, tingkat, id_kelas),
                )
                if cursor.rowcount == 0:
                    raise LookupError("Kelas tidak ditemukan.")
    except sqlite3.IntegrityError as error:
        if "kelas.nama_kelas" in str(error):
            raise ValueError("Nama kelas tersebut sudah digunakan.") from error
        raise


def hapus_kelas(id_kelas: int, db_path: str | Path = DB_PATH) -> None:
    """Delete a class only when it has no associated students."""
    try:
        with closing(get_connection(db_path)) as connection:
            with connection:
                cursor = connection.execute(
                    "DELETE FROM kelas WHERE id_kelas = ?", (id_kelas,)
                )
                if cursor.rowcount == 0:
                    raise LookupError("Kelas tidak ditemukan.")
    except sqlite3.IntegrityError as error:
        if "FOREIGN KEY constraint failed" in str(error):
            raise ValueError(
                "Kelas tidak dapat dihapus karena masih memiliki siswa."
            ) from error
        raise
