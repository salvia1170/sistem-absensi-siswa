"""CRUD operations for teacher records."""

import sqlite3
from contextlib import closing
from pathlib import Path

from database import DB_PATH, get_connection


def tambah_guru(
    nama_guru: str, nip: str | None = None, db_path: str | Path = DB_PATH
) -> int:
    """Add a teacher and return the generated ID."""
    nama_guru = nama_guru.strip()
    nip = nip.strip() if nip else None
    if not nama_guru:
        raise ValueError("Nama guru wajib diisi.")
    if nip == "":
        nip = None

    try:
        with closing(get_connection(db_path)) as connection:
            with connection:
                cursor = connection.execute(
                    "INSERT INTO guru (nama_guru, nip) VALUES (?, ?)",
                    (nama_guru, nip),
                )
                return cursor.lastrowid
    except sqlite3.IntegrityError as error:
        if "guru.nip" in str(error):
            raise ValueError(f"NIP {nip} sudah terdaftar.") from error
        raise


def daftar_guru(cari: str = "", db_path: str | Path = DB_PATH) -> list[dict]:
    """List teachers, optionally searching by name or NIP."""
    cari = cari.strip()
    query = "SELECT id_guru, nama_guru, nip FROM guru"
    parameters: tuple = ()
    if cari:
        query += " WHERE nama_guru LIKE ? OR nip LIKE ?"
        pattern = f"%{cari}%"
        parameters = (pattern, pattern)
    query += " ORDER BY nama_guru, id_guru"

    with closing(get_connection(db_path)) as connection:
        rows = connection.execute(query, parameters).fetchall()
    return [dict(row) for row in rows]


def ambil_guru(id_guru: int, db_path: str | Path = DB_PATH) -> dict | None:
    """Return one teacher, or None if the ID does not exist."""
    with closing(get_connection(db_path)) as connection:
        row = connection.execute(
            "SELECT id_guru, nama_guru, nip FROM guru WHERE id_guru = ?",
            (id_guru,),
        ).fetchone()
    return dict(row) if row else None


def ubah_guru(
    id_guru: int,
    nama_guru: str,
    nip: str | None = None,
    db_path: str | Path = DB_PATH,
) -> None:
    """Update a teacher's name and optional NIP."""
    nama_guru = nama_guru.strip()
    nip = nip.strip() if nip else None
    if not nama_guru:
        raise ValueError("Nama guru wajib diisi.")
    if nip == "":
        nip = None

    try:
        with closing(get_connection(db_path)) as connection:
            with connection:
                cursor = connection.execute(
                    """
                    UPDATE guru
                    SET nama_guru = ?, nip = ?
                    WHERE id_guru = ?
                    """,
                    (nama_guru, nip, id_guru),
                )
                if cursor.rowcount == 0:
                    raise LookupError("Guru tidak ditemukan.")
    except sqlite3.IntegrityError as error:
        if "guru.nip" in str(error):
            raise ValueError(f"NIP {nip} sudah terdaftar.") from error
        raise


def hapus_guru(id_guru: int, db_path: str | Path = DB_PATH) -> None:
    """Delete a teacher by ID."""
    with closing(get_connection(db_path)) as connection:
        with connection:
            cursor = connection.execute(
                "DELETE FROM guru WHERE id_guru = ?", (id_guru,)
            )
            if cursor.rowcount == 0:
                raise LookupError("Guru tidak ditemukan.")
