"""Attendance entry and editing operations."""

import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from database import DB_PATH, get_connection


STATUS_ABSENSI = ("Hadir", "Sakit", "Izin", "Alpa", "Terlambat")


def _validasi_tanggal(tanggal: str) -> str:
    """Validate and return a date in the required YYYY-MM-DD format."""
    try:
        parsed = datetime.strptime(tanggal, "%Y-%m-%d")
    except (TypeError, ValueError) as error:
        raise ValueError("Tanggal harus valid dengan format YYYY-MM-DD.") from error
    if parsed.strftime("%Y-%m-%d") != tanggal:
        raise ValueError("Tanggal harus valid dengan format YYYY-MM-DD.")
    return tanggal


def _validasi_status(status: str) -> str:
    if status not in STATUS_ABSENSI:
        daftar_status = ", ".join(STATUS_ABSENSI)
        raise ValueError(f"Status harus salah satu dari: {daftar_status}.")
    return status


def daftar_siswa_absensi(
    id_kelas: int, tanggal: str, db_path: str | Path = DB_PATH
) -> list[dict]:
    """List a class roster and any attendance already saved for the date."""
    tanggal = _validasi_tanggal(tanggal)
    with closing(get_connection(db_path)) as connection:
        class_row = connection.execute(
            "SELECT 1 FROM kelas WHERE id_kelas = ?", (id_kelas,)
        ).fetchone()
        if class_row is None:
            raise LookupError("Kelas tidak ditemukan.")

        rows = connection.execute(
            """
            SELECT siswa.nis, siswa.nama_siswa, siswa.jenis_kelamin,
                   absensi.status, absensi.keterangan
            FROM siswa
            LEFT JOIN absensi
                ON absensi.nis = siswa.nis AND absensi.tanggal = ?
            WHERE siswa.id_kelas = ?
            ORDER BY siswa.nama_siswa, siswa.nis
            """,
            (tanggal, id_kelas),
        ).fetchall()
    return [dict(row) for row in rows]


def simpan_absensi(
    id_kelas: int,
    tanggal: str,
    catatan: list[dict],
    db_path: str | Path = DB_PATH,
) -> None:
    """Save all attendance for a class and date as one transaction.

    Each record must contain ``nis``, ``status``, and optional ``keterangan``.
    The submitted NIS values must match the class roster exactly.
    """
    tanggal = _validasi_tanggal(tanggal)
    if not catatan:
        raise ValueError("Tidak ada data absensi untuk disimpan.")

    records = []
    for item in catatan:
        nis = item.get("nis", "").strip()
        status = _validasi_status(item.get("status"))
        keterangan = item.get("keterangan")
        keterangan = keterangan.strip() if keterangan else None
        records.append((nis, status, keterangan))

    submitted_nis = [record[0] for record in records]
    if any(not nis for nis in submitted_nis):
        raise ValueError("NIS siswa wajib diisi.")
    if len(submitted_nis) != len(set(submitted_nis)):
        raise ValueError("Daftar absensi memuat NIS siswa yang sama lebih dari sekali.")

    try:
        with closing(get_connection(db_path)) as connection:
            with connection:
                class_row = connection.execute(
                    "SELECT 1 FROM kelas WHERE id_kelas = ?", (id_kelas,)
                ).fetchone()
                if class_row is None:
                    raise LookupError("Kelas tidak ditemukan.")

                roster = {
                    row["nis"]
                    for row in connection.execute(
                        "SELECT nis FROM siswa WHERE id_kelas = ?", (id_kelas,)
                    )
                }
                if not roster:
                    raise ValueError("Kelas ini belum memiliki siswa.")
                if set(submitted_nis) != roster:
                    raise ValueError(
                        "Data absensi harus mencakup setiap siswa di kelas "
                        "tepat satu kali."
                    )

                connection.executemany(
                    """
                    INSERT INTO absensi (nis, tanggal, status, keterangan)
                    VALUES (?, ?, ?, ?)
                    """,
                    [
                        (nis, tanggal, status, keterangan)
                        for nis, status, keterangan in records
                    ],
                )
    except sqlite3.IntegrityError as error:
        message = str(error)
        if "UNIQUE constraint failed: absensi.nis, absensi.tanggal" in message:
            raise ValueError(
                "Absensi untuk tanggal ini sudah tersimpan. "
                "Muat data yang ada lalu gunakan fitur edit."
            ) from error
        if "FOREIGN KEY constraint failed" in message:
            raise ValueError("Siswa atau kelas tidak ditemukan.") from error
        raise


def ubah_absensi(
    nis: str,
    tanggal: str,
    status: str,
    keterangan: str | None = None,
    db_path: str | Path = DB_PATH,
) -> None:
    """Edit an existing attendance record without creating a duplicate."""
    nis = nis.strip()
    tanggal = _validasi_tanggal(tanggal)
    status = _validasi_status(status)
    keterangan = keterangan.strip() if keterangan else None
    if not nis:
        raise ValueError("NIS siswa wajib diisi.")

    with closing(get_connection(db_path)) as connection:
        with connection:
            cursor = connection.execute(
                """
                UPDATE absensi
                SET status = ?, keterangan = ?
                WHERE nis = ? AND tanggal = ?
                """,
                (status, keterangan, nis, tanggal),
            )
            if cursor.rowcount == 0:
                raise LookupError(
                    "Catatan absensi tidak ditemukan; simpan absensi terlebih dahulu."
                )
