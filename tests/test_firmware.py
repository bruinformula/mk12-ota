"""Firmware size, CRC and slicing validation."""

import sys
from pathlib import Path
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pi"))
from ota_can import FirmwareImage, FirmwareError


class FirmwareTests(unittest.TestCase):
    def test_chunks_and_crc32(self):
        image = FirmwareImage(b"123456789")
        self.assertEqual(image.crc32, 0xCBF43926)
        self.assertEqual(list(image.chunks(4)), [
            (0, b"1234"), (1, b"5678"), (2, b"9")
        ])

    def test_empty_and_oversized_files(self):
        with self.assertRaises(FirmwareError):
            FirmwareImage(b"")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "firmware.bin"
            path.write_bytes(b"abcde")
            with self.assertRaises(FirmwareError):
                FirmwareImage.from_file(path, max_bytes=4)
            self.assertEqual(FirmwareImage.from_file(path).size, 5)
