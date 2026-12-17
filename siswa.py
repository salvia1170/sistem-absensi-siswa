"""CRUD operations for students."""

import sqlite3
from contextlib import closing
from pathlib import Path

from database import DB_PATH, get_connection


def tambah_siswa(
    nis: str,
    nama_siswa: str,
    id_kelas: int,
    jenis_kelamin: str | None = None,
    db_path: str | Path = DB_PATH,
) -> None:
    """Add a student after validating required fields and class selection."""
    nis = nis.strip()
    nama_siswa = nama_siswa.strip()
    jenis_kelamin = jenis_kelamin.strip() if jenis_kelamin else None
    if not nis or not nama_siswa:
        raise ValueError("NIS dan nama siswa wajib diisi.")
    if not id_kelas:
        raise ValueError("Kelas siswa wajib dipilih.")

    try:
        with closing(get_connection(db_path)) as connection:
            with connection:
                connection.execute(
                    """
                    INSERT INTO siswa (nis, nama_siswa, jenis_kelamin, id_kelas)
                    VALUES (?, ?, ?, ?)
                    """,
                    (nis, nama_siswa, jenis_kelamin, id_kelas),
                )
    except sqlite3.IntegrityError as error:
        message = str(error)
        if "siswa.nis" in message:
            raise ValueError(f"NIS {nis} sudah terdaftar.") from error
        if "FOREIGN KEY constraint failed" in message:
            raise ValueError("Kelas yang dipilih tidak ditemukan.") from error
        raise


def daftar_siswa(
    cari: str = "", db_path: str | Path = DB_PATH
) -> list[dict]:
    """List students, optionally searching by NIS or student name."""
    cari = cari.strip()
    query = """
        SELECT siswa.nis, siswa.nama_siswa, siswa.jenis_kelamin,
               siswa.id_kelas, kelas.nama_kelas, kelas.tingkat
        FROM siswa
        JOIN kelas ON kelas.id_kelas = siswa.id_kelas
    """
    parameters: tuple = ()
    if cari:
        query += " WHERE siswa.nis LIKE ? OR siswa.nama_siswa LIKE ?"
        pattern = f"%{cari}%"
        parameters = (pattern, pattern)
    query += " ORDER BY siswa.nama_siswa, siswa.nis"

    with closing(get_connection(db_path)) as connection:
        rows = connection.execute(query, parameters).fetchall()
    return [dict(row) for row in rows]


def ambil_siswa(nis: str, db_path: str | Path = DB_PATH) -> dict | None:
    """Return one student with class details, or None if not found."""
    with closing(get_connection(db_path)) as connection:
        row = connection.execute(
            """
            SELECT siswa.nis, siswa.nama_siswa, siswa.jenis_kelamin,
                   siswa.id_kelas, kelas.nama_kelas, kelas.tingkat
            FROM siswa
            JOIN kelas ON kelas.id_kelas = siswa.id_kelas
            WHERE siswa.nis = ?
            """,
            (nis.strip(),),
        ).fetchone()
    return dict(row) if row else None


def ubah_siswa(
    nis: str,
    nama_siswa: str,
    id_kelas: int,
    jenis_kelamin: str | None = None,
    db_path: str | Path = DB_PATH,
) -> None:
    """Update a student's details without changing their NIS."""
    nis = nis.strip()
    nama_siswa = nama_siswa.strip()
    jenis_kelamin = jenis_kelamin.strip() if jenis_kelamin else None
    if not nis or not nama_siswa:
        raise ValueError("NIS dan nama siswa wajib diisi.")
    if not id_kelas:
        raise ValueError("Kelas siswa wajib dipilih.")

    try:
        with closing(get_connection(db_path)) as connection:
            with connection:
                cursor = connection.execute(
                    """
                    UPDATE siswa
                    SET nama_siswa = ?, jenis_kelamin = ?, id_kelas = ?
                    WHERE nis = ?
                    """,
                    (nama_siswa, jenis_kelamin, id_kelas, nis),
                )
                if cursor.rowcount == 0:
                    raise LookupError("Siswa tidak ditemukan.")
    except sqlite3.IntegrityError as error:
        if "FOREIGN KEY constraint failed" in str(error):
            raise ValueError("Kelas yang dipilih tidak ditemukan.") from error
        raise


def hapus_siswa(nis: str, db_path: str | Path = DB_PATH) -> None:
    """Delete a student only when they have no attendance history."""
    try:
        with closing(get_connection(db_path)) as connection:
            with connection:
                cursor = connection.execute(
                    "DELETE FROM siswa WHERE nis = ?", (nis.strip(),)
                )
                if cursor.rowcount == 0:
                    raise LookupError("Siswa tidak ditemukan.")
    except sqlite3.IntegrityError as error:
        if "FOREIGN KEY constraint failed" in str(error):
            raise ValueError(
                "Siswa tidak dapat dihapus karena memiliki riwayat absensi."
            ) from error
        raise
