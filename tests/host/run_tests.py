"""Build the C host suite and verify CRC and parsing with independent Python data.

Run from any directory with Python 3 and GCC on Linux/WSL. Generated files
remain under build/host. ctypes calls the compiled C functions directly.
"""

import argparse
import ctypes
import os
from pathlib import Path
import random
import struct
import subprocess
import sys
import unittest
import zlib

from header_fixtures import make_header, seal_header


ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "build" / "host"
FLAGS = ["-std=c11", "-Wall", "-Wextra", "-Werror", "-pedantic", "-UNDEBUG", "-Iprotocol"]


def build_and_run_c_tests(sanitize=False):
    BUILD.mkdir(parents=True, exist_ok=True)
    extra_flags = []
    environment = os.environ.copy()
    if sanitize:
        extra_flags = ["-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-g"]
        environment["UBSAN_OPTIONS"] = "halt_on_error=1"
    for name in ("test_flash_layout", "test_image_header_layout", "test_crc32", "test_image_parser"):
        sources = [f"tests/host/{name}.c"]
        if name in ("test_crc32", "test_image_parser"):
            sources.append("protocol/crc32.c")
        if name == "test_image_parser":
            sources.append("protocol/image_parser.c")
        executable = BUILD / name
        subprocess.run(["gcc", *FLAGS, *extra_flags, *sources, "-o", str(executable)], cwd=ROOT, check=True)
        subprocess.run([str(executable)], env=environment, check=True)

    # Python loads this library in its own process. Sanitizers run on the C
    # executables above; this library provides independent cross-language tests.
    subprocess.run(
        ["gcc", *FLAGS, "-shared", "-fPIC", "protocol/crc32.c", "protocol/image_parser.c",
         "-o", str(BUILD / "libota_host.so")],
        cwd=ROOT,
        check=True,
    )


class CrcAgreementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = ctypes.CDLL(str(BUILD / "libota_host.so"))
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


class DecodedHeader(ctypes.Structure):
    """Native C output layout, distinct from the image's stored byte layout."""

    _fields_ = [
        ("format_version", ctypes.c_uint16),
        ("board_id", ctypes.c_uint16),
        ("slot_id", ctypes.c_uint8),
        ("version_major", ctypes.c_uint16),
        ("version_minor", ctypes.c_uint16),
        ("version_patch", ctypes.c_uint16),
        ("load_address", ctypes.c_uint32),
        ("payload_size", ctypes.c_uint32),
        ("payload_crc", ctypes.c_uint32),
        ("git_hash", ctypes.c_char * 13),
        ("build_time", ctypes.c_uint32),
        ("flags", ctypes.c_uint8),
        ("header_crc", ctypes.c_uint32),
    ]


class HeaderParserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = ctypes.CDLL(str(BUILD / "libota_host.so"))
        cls.library.ota_image_header_parse.argtypes = [
            ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(DecodedHeader)
        ]
        cls.library.ota_image_header_parse.restype = ctypes.c_int

    def parse(self, data, expected=0):
        output = DecodedHeader()
        ctypes.memset(ctypes.byref(output), 0xA5, ctypes.sizeof(output))
        before = bytes(output)
        result = self.library.ota_image_header_parse(bytes(data), len(data), ctypes.byref(output))
        self.assertEqual(result, expected)
        if expected != 0:
            self.assertEqual(bytes(output), before)
        return output

    def test_python_headers_decode_every_field(self):
        for slot in (0, 1):
            for flags in (0, 1, 3):
                with self.subTest(slot=slot, flags=flags):
                    header = make_header(slot=slot, flags=flags)
                    output = self.parse(header)
                    self.assertEqual(output.format_version, 1)
                    self.assertEqual(output.board_id, 0x1234)
                    self.assertEqual(output.slot_id, slot)
                    self.assertEqual(output.version_major, 0x1234)
                    self.assertEqual(output.version_minor, 0x5678)
                    self.assertEqual(output.version_patch, 0x9ABC)
                    self.assertEqual(output.load_address, 0x08020400 if slot == 0 else 0x08080400)
                    self.assertEqual(output.payload_size, 8)
                    self.assertEqual(output.payload_crc, zlib.crc32(bytes(range(8))))
                    self.assertEqual(output.git_hash, b"012345abcdef")
                    self.assertEqual(output.build_time, 1767225600)
                    self.assertEqual(output.flags, flags)
                    self.assertEqual(output.header_crc, zlib.crc32(header[:1020]))

    def test_crc_and_intrinsic_rejections(self):
        # Independently specified result numbers match the public C enum.
        for offset, value, expected in (
            (0, 0, 3), (4, 2, 4), (8, 2, 6), (43, 2, 7),
            (43, 4, 7), (44, 1, 8), (107, 1, 8), (108, 1, 8),
            (1019, 1, 8), (27, ord("G"), 9), (38, 0, 9), (27, 255, 9),
        ):
            with self.subTest(offset=offset, value=value):
                header = make_header()
                header[offset] = value
                self.parse(seal_header(header), expected)
        header = make_header()
        header[39] ^= 1
        self.parse(header, 5)
        header = make_header()
        header[1023] ^= 1
        self.parse(header, 5)

    def test_trailing_bytes_are_ignored(self):
        header = make_header()
        first = self.parse(header)
        second = self.parse(header + b"payload")
        for name, _ in DecodedHeader._fields_:
            self.assertEqual(getattr(first, name), getattr(second, name))

    def test_unsigned_values_decode_without_truncation(self):
        header = make_header()
        struct.pack_into("<H", header, 6, 0xFFFF)
        struct.pack_into("<HHH", header, 9, 0xFFFF, 0, 0xFFFF)
        for offset in (15, 19, 23, 39):
            struct.pack_into("<I", header, offset, 0xFFFFFFFF)
        output = self.parse(seal_header(header))
        self.assertEqual(output.board_id, 0xFFFF)
        self.assertEqual(output.version_major, 0xFFFF)
        self.assertEqual(output.version_minor, 0)
        self.assertEqual(output.version_patch, 0xFFFF)
        self.assertEqual(output.load_address, 0xFFFFFFFF)
        self.assertEqual(output.payload_size, 0xFFFFFFFF)
        self.assertEqual(output.payload_crc, 0xFFFFFFFF)
        self.assertEqual(output.build_time, 0xFFFFFFFF)


if __name__ == "__main__":
    arguments = argparse.ArgumentParser(description=__doc__)
    arguments.add_argument("--sanitize", action="store_true", help="Run C executables with address/undefined sanitizers")
    options, remaining = arguments.parse_known_args()
    build_and_run_c_tests(sanitize=options.sanitize)
    unittest.main(argv=[sys.argv[0], *remaining], verbosity=2)
