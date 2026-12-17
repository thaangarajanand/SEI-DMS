import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.format_recognizer import recognize_format
from core.entity_extractor import extract_entities
from core.scanner import EnterpriseScanner

class TestSEIDocIntelligence(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.test_path = Path(self.temp_dir.name)
        backup_sub = self.test_path / "backup 1" / "You tube"
        backup_sub.mkdir(parents=True)

        (backup_sub / "VID_20210502_061050.mp4").write_bytes(b"FAKE_MP4_DATA")
        (self.test_path / "photo_2022.jpg").write_bytes(b"FAKE_JPG_DATA")
        (self.test_path / "INV_2025_ABC.txt").write_text(
            "TAX INVOICE\nInvoice No: INV-2025-889\nCustomer Name: ABC Company\nDate: 2025-04-12",
            encoding="utf-8"
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_backup_and_media_recognition(self):
        mp4_path = str(self.test_path / "backup 1" / "You tube" / "VID_20210502_061050.mp4")
        fmt = recognize_format(mp4_path)
        self.assertEqual(fmt["format_category"], "Audio/Video")
        ent = extract_entities("VID_20210502_061050.mp4", "", "2021-09-16 09:56:32", "Audio/Video", file_path=mp4_path, created_date="2024-08-27 20:33:06")
        self.assertEqual(ent["is_backup_file"], 1)
        self.assertEqual(ent["doc_year"], "2021")

    def test_scan_counts(self):
        sc = EnterpriseScanner()
        sc.scan_directories([str(self.test_path)])
        self.assertEqual(sc.stats["scanned"], 3)
        self.assertEqual(sc.stats["processed"], 3)

if __name__ == "__main__":
    unittest.main()
