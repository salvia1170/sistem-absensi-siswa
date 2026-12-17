"""Tests for teacher CRUD operations."""

import tempfile
import unittest
from pathlib import Path

from database import initialize_database
from guru import (
    ambil_guru,
    daftar_guru,
    hapus_guru,
    tambah_guru,
    ubah_guru,
)


class TeacherCrudTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_absensi.db"
        initialize_database(self.db_path)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_teacher_can_be_created_listed_updated_and_deleted(self) -> None:
        teacher_id = tambah_guru("  Ibu Sari  ", "  12345  ", self.db_path)

        self.assertEqual(ambil_guru(teacher_id, self.db_path)["nama_guru"], "Ibu Sari")
        self.assertEqual(daftar_guru("123", self.db_path)[0]["id_guru"], teacher_id)

        ubah_guru(teacher_id, "Sari Utami", db_path=self.db_path)
        teacher = ambil_guru(teacher_id, self.db_path)
        self.assertEqual(teacher["nama_guru"], "Sari Utami")
        self.assertIsNone(teacher["nip"])

        hapus_guru(teacher_id, self.db_path)
        self.assertEqual(daftar_guru(db_path=self.db_path), [])

    def test_nip_is_optional_and_blank_nip_is_stored_as_null(self) -> None:
        first_id = tambah_guru("Pak Budi", db_path=self.db_path)
        second_id = tambah_guru("Bu Ani", "  ", self.db_path)

        self.assertIsNone(ambil_guru(first_id, self.db_path)["nip"])
        self.assertIsNone(ambil_guru(second_id, self.db_path)["nip"])

    def test_duplicate_nip_is_rejected(self) -> None:
        tambah_guru("Pak Budi", "12345", self.db_path)

        with self.assertRaisesRegex(ValueError, "sudah terdaftar"):
            tambah_guru("Bu Ani", "12345", self.db_path)

    def test_teacher_name_is_required(self) -> None:
        with self.assertRaisesRegex(ValueError, "wajib diisi"):
            tambah_guru("  ", db_path=self.db_path)

    def test_missing_teacher_raises_lookup_error(self) -> None:
        with self.assertRaisesRegex(LookupError, "tidak ditemukan"):
            ubah_guru(999, "Guru Tidak Ada", db_path=self.db_path)

        with self.assertRaisesRegex(LookupError, "tidak ditemukan"):
            hapus_guru(999, self.db_path)


if __name__ == "__main__":
    unittest.main()
