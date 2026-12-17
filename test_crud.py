"""Tests for class and student CRUD operations."""

import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from database import get_connection, initialize_database
from kelas import (
    ambil_kelas,
    daftar_kelas,
    hapus_kelas,
    tambah_kelas,
    ubah_kelas,
)
from siswa import (
    ambil_siswa,
    daftar_siswa,
    hapus_siswa,
    tambah_siswa,
    ubah_siswa,
)


class ClassAndStudentCrudTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_absensi.db"
        initialize_database(self.db_path)
        self.class_id = tambah_kelas("VII A", "VII", self.db_path)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_class_can_be_created_listed_updated_and_deleted(self) -> None:
        self.assertEqual(daftar_kelas(self.db_path)[0]["nama_kelas"], "VII A")

        ubah_kelas(self.class_id, "VII B", "VII", self.db_path)
        self.assertEqual(ambil_kelas(self.class_id, self.db_path)["nama_kelas"], "VII B")

        hapus_kelas(self.class_id, self.db_path)
        self.assertEqual(daftar_kelas(self.db_path), [])

    def test_duplicate_class_name_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "sudah digunakan"):
            tambah_kelas("VII A", "VII", self.db_path)

    def test_student_can_be_created_searched_updated_and_deleted(self) -> None:
        tambah_siswa("1001", "Ayu", self.class_id, "Perempuan", self.db_path)

        self.assertEqual(ambil_siswa("1001", self.db_path)["nama_siswa"], "Ayu")
        self.assertEqual(daftar_siswa("100", self.db_path)[0]["nis"], "1001")
        self.assertEqual(daftar_siswa("ayu", self.db_path)[0]["nis"], "1001")

        ubah_siswa("1001", "Ayu Putri", self.class_id, db_path=self.db_path)
        self.assertEqual(
            ambil_siswa("1001", self.db_path)["nama_siswa"], "Ayu Putri"
        )

        hapus_siswa("1001", self.db_path)
        self.assertEqual(daftar_siswa(db_path=self.db_path), [])

    def test_duplicate_nis_is_rejected(self) -> None:
        tambah_siswa("1001", "Ayu", self.class_id, db_path=self.db_path)

        with self.assertRaisesRegex(ValueError, "sudah terdaftar"):
            tambah_siswa("1001", "Budi", self.class_id, db_path=self.db_path)

    def test_student_requires_existing_class(self) -> None:
        with self.assertRaisesRegex(ValueError, "tidak ditemukan"):
            tambah_siswa("1001", "Ayu", 999, db_path=self.db_path)

    def test_class_with_students_cannot_be_deleted(self) -> None:
        tambah_siswa("1001", "Ayu", self.class_id, db_path=self.db_path)

        with self.assertRaisesRegex(ValueError, "masih memiliki siswa"):
            hapus_kelas(self.class_id, self.db_path)

    def test_student_with_attendance_cannot_be_deleted(self) -> None:
        tambah_siswa("1001", "Ayu", self.class_id, db_path=self.db_path)
        with closing(get_connection(self.db_path)) as connection:
            with connection:
                connection.execute(
                    """
                    INSERT INTO absensi (nis, tanggal, status)
                    VALUES (?, ?, ?)
                    """,
                    ("1001", "2026-10-21", "Hadir"),
                )

        with self.assertRaisesRegex(ValueError, "riwayat absensi"):
            hapus_siswa("1001", self.db_path)

    def test_required_student_fields_are_validated(self) -> None:
        with self.assertRaisesRegex(ValueError, "wajib diisi"):
            tambah_siswa(" ", "Ayu", self.class_id, db_path=self.db_path)


if __name__ == "__main__":
    unittest.main()
