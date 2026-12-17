"""Tests for database schema creation and constraints."""

import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from database import get_connection, initialize_database


class DatabaseSchemaTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_absensi.db"
        initialize_database(self.db_path)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_creates_all_required_tables(self) -> None:
        with closing(get_connection(self.db_path)) as connection:
            tables = {
                row["name"]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }

        self.assertTrue({"kelas", "siswa", "guru", "absensi"}.issubset(tables))

    def test_foreign_keys_are_enabled_on_each_connection(self) -> None:
        with closing(get_connection(self.db_path)) as connection:
            enabled = connection.execute("PRAGMA foreign_keys").fetchone()[0]

        self.assertEqual(enabled, 1)

    def test_schema_enforces_attendance_status_and_unique_student_date(self) -> None:
        with closing(get_connection(self.db_path)) as connection:
            connection.execute(
                "INSERT INTO kelas (nama_kelas, tingkat) VALUES (?, ?)",
                ("VII A", "VII"),
            )
            connection.execute(
                """
                INSERT INTO siswa (nis, nama_siswa, id_kelas)
                VALUES (?, ?, ?)
                """,
                ("1001", "Ayu", 1),
            )
            connection.execute(
                """
                INSERT INTO absensi (nis, tanggal, status)
                VALUES (?, ?, ?)
                """,
                ("1001", "2026-10-21", "Hadir"),
            )

            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO absensi (nis, tanggal, status)
                    VALUES (?, ?, ?)
                    """,
                    ("1001", "2026-10-21", "Izin"),
                )

            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO absensi (nis, tanggal, status)
                    VALUES (?, ?, ?)
                    """,
                    ("1001", "2026-10-22", "Tidak Hadir"),
                )

    def test_initialization_preserves_existing_data(self) -> None:
        with closing(get_connection(self.db_path)) as connection:
            with connection:
                connection.execute(
                    "INSERT INTO kelas (nama_kelas, tingkat) VALUES (?, ?)",
                    ("VIII B", "VIII"),
                )

        initialize_database(self.db_path)

        with closing(get_connection(self.db_path)) as connection:
            row = connection.execute(
                "SELECT nama_kelas FROM kelas WHERE nama_kelas = ?",
                ("VIII B",),
            ).fetchone()

        self.assertIsNotNone(row)


if __name__ == "__main__":
    unittest.main()
