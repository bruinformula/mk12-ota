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

from header_fixtures import (
    FakeFlash, FLASH_SIZE, HEADER_SIZE, SLOT_SIZE,
    make_header, make_image, seal_header,
)


ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "build" / "host"
FLAGS = ["-std=c11", "-Wall", "-Wextra", "-Werror", "-pedantic", "-UNDEBUG", "-Iprotocol", "-Ibootloader"]


def build_and_run_c_tests(sanitize=False):
    BUILD.mkdir(parents=True, exist_ok=True)
    extra_flags = []
    environment = os.environ.copy()
    if sanitize:
        extra_flags = ["-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-g"]
        environment["UBSAN_OPTIONS"] = "halt_on_error=1"
    flash = FakeFlash()
    for slot in (0, 1):
        flash.install(slot, make_image(slot=slot))
    fixture_path = BUILD / "flash_fixture.bin"
    fixture_path.write_bytes(flash.data)
    slot_tests = ("test_slot_validation", "test_boot_selection", "demo_boot_selection")
    for name in ("test_flash_layout", "test_image_header_layout", "test_crc32", "test_image_parser", *slot_tests):
        sources = [f"tests/host/{name}.c"]
        if name in ("test_crc32", "test_image_parser", *slot_tests):
            sources.append("protocol/crc32.c")
        if name in ("test_image_parser", *slot_tests):
            sources.append("protocol/image_parser.c")
        if name in slot_tests:
            sources.extend(["bootloader/slot_validation.c", "tests/host/fake_flash.c"])
        if name in ("test_boot_selection", "demo_boot_selection"):
            sources.append("bootloader/boot_selection.c")
        executable = BUILD / name
        subprocess.run(["gcc", *FLAGS, *extra_flags, *sources, "-o", str(executable)], cwd=ROOT, check=True)
        arguments = [str(executable)]
        if name in slot_tests:
            arguments.append(str(fixture_path))
        subprocess.run(arguments, env=environment, check=True)

    # Python loads this library in its own process. Sanitizers run on the C
    # executables above; this library provides independent cross-language tests.
    subprocess.run(
        ["gcc", *FLAGS, "-shared", "-fPIC", "protocol/crc32.c", "protocol/image_parser.c", "bootloader/slot_validation.c", "bootloader/boot_selection.c",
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


class FakeFlashTests(unittest.TestCase):
    def test_empty_flash_is_erased(self):
        flash = FakeFlash()
        self.assertEqual(len(flash.data), FLASH_SIZE)
        self.assertEqual(flash.data, b"\xff" * FLASH_SIZE)
        self.assertEqual(len(flash.slot(0)), SLOT_SIZE)
        self.assertEqual(len(flash.slot(1)), SLOT_SIZE)

    def test_images_occupy_only_their_slots(self):
        flash = FakeFlash()
        images = [make_image(slot=slot) for slot in (0, 1)]
        for slot, image in enumerate(images):
            flash.install(slot, image)
            self.assertEqual(bytes(flash.slot(slot)[:len(image)]), image)
            self.assertEqual(bytes(flash.slot(slot)[len(image):]), b"\xff" * (SLOT_SIZE - len(image)))
        self.assertEqual(flash.data[:128 * 1024], b"\xff" * (128 * 1024))
        self.assertEqual(flash.data[-128 * 1024:], b"\xff" * (128 * 1024))
        # Replacing A must preserve every byte in B.
        before = bytes(flash.slot(1))
        flash.install(0, make_image(slot=0, payload=b"\x00" * 16))
        self.assertEqual(bytes(flash.slot(1)), before)

    def test_packaged_image_crcs_and_startup_words(self):
        for slot in (0, 1):
            image = make_image(slot=slot)
            app_base = 0x08020400 if slot == 0 else 0x08080400
            self.assertEqual(struct.unpack_from("<I", image, 1020)[0], zlib.crc32(image[:1020]))
            self.assertEqual(struct.unpack_from("<I", image, 19)[0], len(image) - HEADER_SIZE)
            self.assertEqual(struct.unpack_from("<I", image, 23)[0], zlib.crc32(image[HEADER_SIZE:]))
            self.assertEqual(struct.unpack_from("<II", image, HEADER_SIZE), (0x24050000, app_base + 9))
            self.assertEqual(image, make_image(slot=slot))

    def test_fixture_bounds(self):
        flash = FakeFlash()
        for slot in (-1, 2):
            with self.assertRaises(ValueError):
                flash.slot(slot)
            with self.assertRaises(ValueError):
                make_image(slot=slot)
        for length in (0, 7, SLOT_SIZE - HEADER_SIZE + 1):
            with self.assertRaises(ValueError):
                make_image(payload=bytes(length))
        with self.assertRaises(ValueError):
            flash.install(0, bytes(SLOT_SIZE + 1))


class SlotView(ctypes.Structure):
    _fields_ = [("data", ctypes.c_void_p), ("size", ctypes.c_size_t)]


class SlotReport(ctypes.Structure):
    _fields_ = [("result", ctypes.c_int), ("header_result", ctypes.c_int), ("header", DecodedHeader)]


class SlotValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = ctypes.CDLL(str(BUILD / "libota_host.so"))
        cls.library.ota_slot_validate.argtypes = [SlotView, ctypes.c_uint16, ctypes.c_uint8]
        cls.library.ota_slot_validate.restype = SlotReport

    def validate(self, flash, slot, board=0x1234):
        view = flash.slot(slot)
        buffer = (ctypes.c_uint8 * len(view)).from_buffer(view)
        return self.library.ota_slot_validate(SlotView(ctypes.addressof(buffer), len(view)), board, slot)

    def test_independent_a_b_images_and_full_flash_preservation(self):
        flash = FakeFlash()
        for slot in (0, 1):
            flash.install(slot, make_image(slot=slot))
        before = bytes(flash.data)
        for slot in (0, 1):
            report = self.validate(flash, slot)
            self.assertEqual(report.result, 0)
            self.assertEqual(report.header.slot_id, slot)
            self.assertEqual(report.header.board_id, 0x1234)
            self.assertEqual(self.validate(flash, slot, board=0x5678).result, 4)
        self.assertEqual(bytes(flash.data), before)

    def test_rejections_on_both_slots(self):
        for slot in (0, 1):
            for offset, value, expected in (
                (6, 0, 4), (8, 1 - slot, 5), (15, 0, 6),
                (19, 0, 7), (19, 0xFFFFFFFF, 7), (23, 0, 8),
            ):
                with self.subTest(slot=slot, offset=offset, value=value):
                    flash = FakeFlash()
                    image = make_image(slot=slot)
                    if offset == 8:
                        image[offset] = value
                    elif offset == 6:
                        struct.pack_into("<H", image, offset, value)
                    else:
                        struct.pack_into("<I", image, offset, value)
                    image[:1024] = seal_header(image[:1024])
                    flash.install(slot, image)
                    self.assertEqual(self.validate(flash, slot).result, expected)

    def test_erased_and_corrupted_slots(self):
        flash = FakeFlash()
        for slot in (0, 1):
            self.assertEqual(self.validate(flash, slot).result, 3)
            image = make_image(slot=slot)
            image[-1] ^= 1
            flash.install(slot, image)
            self.assertEqual(self.validate(flash, slot).result, 8)


class BootReport(ctypes.Structure):
    _fields_ = [("choice", ctypes.c_int), ("slot_a", SlotReport), ("slot_b", SlotReport)]


class BootSelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = ctypes.CDLL(str(BUILD / "libota_host.so"))
        cls.library.ota_boot_choose.argtypes = [SlotView, SlotView, ctypes.c_uint16, ctypes.c_int]
        cls.library.ota_boot_choose.restype = BootReport

    def test_full_decision_table_on_independent_images(self):
        for valid_a in (False, True):
            for valid_b in (False, True):
                flash = FakeFlash()
                for slot, valid in enumerate((valid_a, valid_b)):
                    image = make_image(slot=slot)
                    if not valid:
                        image[-1] ^= 1
                    flash.install(slot, image)
                before = bytes(flash.data)
                buffers = [(ctypes.c_uint8 * SLOT_SIZE).from_buffer(flash.slot(slot)) for slot in (0, 1)]
                views = [SlotView(ctypes.addressof(buffer), SLOT_SIZE) for buffer in buffers]
                for preference in (0, 1, -1, 2, 255):
                    with self.subTest(valid_a=valid_a, valid_b=valid_b, preference=preference):
                        report = self.library.ota_boot_choose(*views, 0x1234, preference)
                        expected = 2  # Recovery when neither image is valid.
                        if valid_a and valid_b:
                            expected = 1 if preference == 1 else 0
                        elif valid_a:
                            expected = 0
                        elif valid_b:
                            expected = 1
                        self.assertEqual(report.choice, expected)
                        self.assertEqual(report.slot_a.result, 0 if valid_a else 8)
                        self.assertEqual(report.slot_b.result, 0 if valid_b else 8)
                        self.assertEqual(bytes(flash.data), before)


if __name__ == "__main__":
    arguments = argparse.ArgumentParser(description=__doc__)
    arguments.add_argument("--sanitize", action="store_true", help="Run C executables with address/undefined sanitizers")
    options, remaining = arguments.parse_known_args()
    build_and_run_c_tests(sanitize=options.sanitize)
    unittest.main(argv=[sys.argv[0], *remaining], verbosity=2)
