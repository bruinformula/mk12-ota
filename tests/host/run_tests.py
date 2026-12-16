"""Build the current C host suite and compare its CRC against Python zlib.

Run from any directory with Python 3 and GCC on Linux/WSL. Generated files
remain under build/host. ctypes calls the compiled C functions directly.
"""

import ctypes
from pathlib import Path
import random
import subprocess
import unittest
import zlib


ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "build" / "host"
FLAGS = ["-std=c11", "-Wall", "-Wextra", "-Werror", "-pedantic", "-UNDEBUG", "-Iprotocol"]


def build_and_run_c_tests():
    BUILD.mkdir(parents=True, exist_ok=True)
    for name in ("test_flash_layout", "test_image_header_layout", "test_crc32"):
        sources = [f"tests/host/{name}.c"]
        if name == "test_crc32":
            sources.append("protocol/crc32.c")
        executable = BUILD / name
        subprocess.run(["gcc", *FLAGS, *sources, "-o", str(executable)], cwd=ROOT, check=True)
        subprocess.run([str(executable)], check=True)


class CrcAgreementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        library = BUILD / "libota_crc32.so"
        subprocess.run(
            ["gcc", *FLAGS, "-shared", "-fPIC", "protocol/crc32.c", "-o", str(library)],
            cwd=ROOT,
            check=True,
        )
        cls.library = ctypes.CDLL(str(library))
        cls.library.ota_crc32.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
        cls.library.ota_crc32.restype = ctypes.c_uint32
        cls.library.ota_crc32_update.argtypes = [ctypes.c_uint32, ctypes.c_void_p, ctypes.c_size_t]
        cls.library.ota_crc32_update.restype = ctypes.c_uint32

    def test_binary_inputs_match_zlib(self):
        rng = random.Random(0)
        cases = [b"", b"123456789", bytes(range(256)), b"\x00" * 1024, b"\xff" * 1024]
        for length in (1, 7, 8, 31, 32, 33, 255, 256, 257, 1023, 1024, 1025, 392192):
            cases.append(bytes(rng.randrange(256) for _ in range(length)))
        for data in cases:
            with self.subTest(length=len(data), prefix=data[:4]):
                self.assertEqual(self.library.ota_crc32(data, len(data)), zlib.crc32(data))

    def test_every_split_matches_zlib(self):
        data = bytes(range(256))
        expected = zlib.crc32(data)
        for split in range(len(data) + 1):
            with self.subTest(split=split):
                first, second = data[:split], data[split:]
                crc = self.library.ota_crc32(first, len(first))
                crc = self.library.ota_crc32_update(crc, None, 0)
                crc = self.library.ota_crc32_update(crc, second, len(second))
                self.assertEqual(crc, expected)

    def test_nonzero_previous_crc_matches_zlib(self):
        data = b"\x00\xff\x80OTA"
        for previous in (1, 0x12345678, 0xFFFFFFFF):
            with self.subTest(previous=previous):
                result = self.library.ota_crc32_update(previous, data, len(data))
                self.assertEqual(result, zlib.crc32(data, previous))


if __name__ == "__main__":
    build_and_run_c_tests()
    unittest.main(verbosity=2)
