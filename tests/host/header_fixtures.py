"""Independent Python encoding of the documented draft header for host tests.

Offsets are deliberately written from the format table rather than obtained
from the C definitions. Board 0x1234 is synthetic and has no production meaning.
"""

import struct
import zlib

FLASH_BASE = 0x08000000
FLASH_SIZE = 1024 * 1024
SLOT_BASES = (0x08020000, 0x08080000)
SLOT_SIZE = 384 * 1024
HEADER_SIZE = 1024
SYNTHETIC_BOARD_ID = 0x1234


def seal_header(header):
    struct.pack_into("<I", header, 1020, zlib.crc32(header[:1020]))
    return header


def make_header(*, slot=0, flags=1):
    header = bytearray(1024)
    header[0:4] = b"OTA1"
    struct.pack_into("<H", header, 4, 1)
    struct.pack_into("<H", header, 6, SYNTHETIC_BOARD_ID)
    header[8] = slot
    struct.pack_into("<HHH", header, 9, 0x1234, 0x5678, 0x9ABC)
    struct.pack_into("<I", header, 15, 0x08020400 if slot == 0 else 0x08080400)
    struct.pack_into("<I", header, 19, 8)
    struct.pack_into("<I", header, 23, zlib.crc32(bytes(range(8))))
    header[27:39] = b"012345abcdef"
    struct.pack_into("<I", header, 39, 1767225600)
    header[43] = flags
    return seal_header(header)


def make_image(*, slot=0, payload=None):
    """Make a complete synthetic image with plausible H725 startup values."""
    if slot not in (0, 1):
        raise ValueError("Expected slot A (0) or B (1)")
    if payload is None:
        app_base = SLOT_BASES[slot] + HEADER_SIZE
        # Stack starts at AXI RAM's upper boundary; reset targets payload + 8.
        payload = struct.pack("<II", 0x24050000, (app_base + 8) | 1) + bytes(range(24))
    if not 8 <= len(payload) <= SLOT_SIZE - HEADER_SIZE:
        raise ValueError("Synthetic application must fit the slot and include startup words")
    header = make_header(slot=slot)
    struct.pack_into("<I", header, 19, len(payload))
    struct.pack_into("<I", header, 23, zlib.crc32(payload))
    return seal_header(header) + payload


class FakeFlash:
    """Host-only storage for read/boot tests, initially all erased (0xFF).

    Image installation prepares fixtures; it does not model flash programming,
    sector erases, metadata writes, wear, or power loss.
    """

    def __init__(self):
        self.data = bytearray(b"\xff") * FLASH_SIZE

    def slot(self, slot_id):
        if slot_id not in (0, 1):
            raise ValueError("Expected slot A (0) or B (1)")
        offset = SLOT_BASES[slot_id] - FLASH_BASE
        return memoryview(self.data)[offset:offset + SLOT_SIZE]

    def install(self, slot_id, image):
        destination = self.slot(slot_id)
        if len(image) > len(destination):
            raise ValueError("Image exceeds the slot")
        destination[:] = b"\xff" * len(destination)
        destination[:len(image)] = image
