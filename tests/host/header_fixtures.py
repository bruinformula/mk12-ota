"""Independent Python encoding of the documented draft header for host tests.

Offsets are deliberately written from the format table rather than obtained
from the C definitions. Board 0x1234 is synthetic and has no production meaning.
"""

import struct
import zlib


def seal_header(header):
    struct.pack_into("<I", header, 1020, zlib.crc32(header[:1020]))
    return header


def make_header(*, slot=0, flags=1):
    header = bytearray(1024)
    header[0:4] = b"OTA1"
    struct.pack_into("<H", header, 4, 1)
    struct.pack_into("<H", header, 6, 0x1234)
    header[8] = slot
    struct.pack_into("<HHH", header, 9, 0x1234, 0x5678, 0x9ABC)
    struct.pack_into("<I", header, 15, 0x08020400 if slot == 0 else 0x08080400)
    struct.pack_into("<I", header, 19, 8)
    struct.pack_into("<I", header, 23, zlib.crc32(bytes(range(8))))
    header[27:39] = b"012345abcdef"
    struct.pack_into("<I", header, 39, 1767225600)
    header[43] = flags
    return seal_header(header)
