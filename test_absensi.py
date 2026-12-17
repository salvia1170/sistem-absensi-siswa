"""Tests for attendance entry, duplicate protection, and editing."""

import tempfile
import unittest
from pathlib import Path

from absensi import daftar_siswa_absensi, simpan_absensi, ubah_absensi
from database import initialize_database
from kelas import tambah_kelas
from siswa import tambah_siswa


class AttendanceEntryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_absensi.db"
        initialize_database(self.db_path)
        self.class_id = tambah_kelas("VII A", "VII", self.db_path)
        tambah_siswa("1001", "Ayu", self.class_id, db_path=self.db_path)
        tambah_siswa("1002", "Budi", self.class_id, db_path=self.db_path)
        self.date = "2026-10-21"

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_loads_class_roster_with_unsaved_attendance(self) -> None:
        roster = daftar_siswa_absensi(self.class_id, self.date, self.db_path)

        self.assertEqual([student["nis"] for student in roster], ["1001", "1002"])
        self.assertIsNone(roster[0]["status"])
        self.assertIsNone(roster[0]["keterangan"])

    def test_saves_attendance_for_all_students(self) -> None:
        simpan_absensi(
            self.class_id,
            self.date,
            [
                {"nis": "1001", "status": "Hadir", "keterangan": ""},
                {"nis": "1002", "status": "Sakit", "keterangan": "Demam"},
            ],
            self.db_path,
        )

        roster = daftar_siswa_absensi(self.class_id, self.date, self.db_path)
        self.assertEqual(roster[0]["status"], "Hadir")
        self.assertEqual(roster[1]["status"], "Sakit")
        self.assertEqual(roster[1]["keterangan"], "Demam")

    def test_duplicate_date_is_rejected_and_batch_is_rolled_back(self) -> None:
        simpan_absensi(
            self.class_id,
            self.date,
            [
                {"nis": "1001", "status": "Hadir"},
                {"nis": "1002", "status": "Izin"},
            ],
            self.db_path,
        )

        with self.assertRaisesRegex(ValueError, "sudah tersimpan"):
            simpan_absensi(
                self.class_id,
                self.date,
                [
                    {"nis": "1001", "status": "Alpa"},
                    {"nis": "1002", "status": "Alpa"},
                ],
                self.db_path,
            )

        roster = daftar_siswa_absensi(self.class_id, self.date, self.db_path)
        self.assertEqual([student["status"] for student in roster], ["Hadir", "Izin"])

    def test_existing_attendance_can_be_edited(self) -> None:
        simpan_absensi(
            self.class_id,
            self.date,
            [
                {"nis": "1001", "status": "Hadir"},
                {"nis": "1002", "status": "Sakit"},
            ],
            self.db_path,
        )

        ubah_absensi("1001", self.date, "Terlambat", "Datang terlambat", self.db_path)
        roster = daftar_siswa_absensi(self.class_id, self.date, self.db_path)
        self.assertEqual(roster[0]["status"], "Terlambat")
        self.assertEqual(roster[0]["keterangan"], "Datang terlambat")

    def test_rejects_invalid_date_and_status(self) -> None:
        with self.assertRaisesRegex(ValueError, "YYYY-MM-DD"):
            daftar_siswa_absensi(self.class_id, "21-10-2026", self.db_path)

        with self.assertRaisesRegex(ValueError, "Status harus"):
            simpan_absensi(
                self.class_id,
                self.date,
                [
                    {"nis": "1001", "status": "Hadir"},
                    {"nis": "1002", "status": "Tidak hadir"},
                ],
                self.db_path,
            )

    def test_requires_every_student_exactly_once(self) -> None:
        with self.assertRaisesRegex(ValueError, "setiap siswa"):
            simpan_absensi(
                self.class_id,
                self.date,
                [{"nis": "1001", "status": "Hadir"}],
                self.db_path,
            )

        with self.assertRaisesRegex(ValueError, "lebih dari sekali"):
            simpan_absensi(
                self.class_id,
                self.date,
                [
                    {"nis": "1001", "status": "Hadir"},
                    {"nis": "1001", "status": "Sakit"},
                ],
                self.db_path,
            )

    def test_editing_missing_attendance_is_rejected(self) -> None:
        with self.assertRaisesRegex(LookupError, "tidak ditemukan"):
            ubah_absensi("1001", self.date, "Hadir", db_path=self.db_path)


if __name__ == "__main__":
    unittest.main()
