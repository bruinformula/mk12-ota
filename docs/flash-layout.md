# Flash layout (VCU V2, STM32H725RGV3)

Single 1 MB bank, 8 sectors of 128 KB at 0x08000000.

| Sector | Address | Size | Use |
|---|---|---|---|
| S0 | 0x08000000 | 128 KB | Bootloader |
| S1-S3 | 0x08020000 | 384 KB | Slot A |
| S4-S6 | 0x08080000 | 384 KB | Slot B |
| S7 | 0x080E0000 | 128 KB | Metadata (active slot, boot attempts) |

Shared C constants are in `protocol/flash_layout.h`. They encode this proposed
map; team review is still needed before freezing the layout for integration.
Addresses mark the first byte of each region. Region ends are exclusive, so the
first address beyond flash is `0x08100000`.

## Slot contents

Each slot starts with a 1 KB image header, then the app's vector table at slot + 0x400. 1 KB keeps the vector table aligned for VTOR (the H725 has more than 128 vectors, so it needs 1 KB alignment).

Sizes here use binary units: 1 KiB = 1024 bytes. The header occupies 1024 bytes,
leaving at most 392192 bytes (383 KiB) for the payload in each slot. Application
vector addresses are `0x08020400` for A and `0x08080400` for B. The vector table
contains the application's initial stack pointer and interrupt entry points.

### Draft image header format version 1

`protocol/image_header.h` defines the byte layout below. It replaces the earlier
suggested field list, including its four-byte firmware version, with a complete
draft. Idan's review is pending. The VCU board ID still needs assignment.

All offsets are relative to the start of the image header. Multi-byte numeric
fields are unsigned and little-endian. The Git identifier is ASCII text in
reading order. Encode and decode bytes explicitly: casting a byte buffer to a
C structure can introduce padding or unaligned memory accesses.

| Bytes (inclusive) | Field | Size (bytes) | Meaning |
|---|---|---|---|
| 0-3 | magic | 4 | ASCII `OTA1`, numeric value `0x3141544F` |
| 4-5 | format version | 2 | `1` |
| 6-7 | board ID | 2 | Hardware target; VCU value pending review |
| 8 | slot ID | 1 | A = 0, B = 1 |
| 9-10 | firmware major | 2 | First release-version component |
| 11-12 | firmware minor | 2 | Second release-version component |
| 13-14 | firmware patch | 2 | Third release-version component |
| 15-18 | load address | 4 | Application vector-table address |
| 19-22 | payload size | 4 | Exact application binary length |
| 23-26 | payload CRC-32 | 4 | CRC of the declared payload bytes |
| 27-38 | Git hash prefix | 12 | First 12 lowercase hexadecimal characters of the VCU source commit; no NUL terminator |
| 39-42 | build time | 4 | Unix/POSIX seconds since 1970-01-01 00:00:00 UTC |
| 43 | flags | 1 | Bit 0 = development build, bit 1 = uncommitted source changes |
| 44-107 | reserved signature space | 64 | Zero-filled in version 1 |
| 108-1019 | reserved extension space | 912 | Zero-filled in version 1 |
| 1020-1023 | header CRC-32 | 4 | CRC of bytes 0-1019 |

Version 1 permits flag values `0` (clean release), `1` (clean development), and
`3` (development with uncommitted changes). A dirty release (`2`) and unknown
flag bits are invalid. The build process must derive release/development status
from its release policy, including the tracker's prerelease rule for work off
main. Flags alone do not prove the image's origin or trustworthiness.

The build process supplies the VCU commit and build timestamp. Retain the full
commit ID in release records because shortened IDs can become ambiguous. The
timestamp is a 32-bit unsigned value; reject out-of-range values before encoding.
Release tags and prerelease labels can remain in release records alongside the
numeric major/minor/patch version and development flag.

Both CRC fields use the result of Python `zlib.crc32` with its default initial
value. For the nine ASCII bytes `123456789`, the result is `0xCBF43926`.
The payload CRC covers exactly `payload size` bytes starting at slot + 1024,
including the vector table and any gaps present in the application binary.
Trailing padding added solely for flash programming is excluded.
The header CRC covers all first 1020 header bytes, including the payload CRC,
flags and reserved spaces. Its own four bytes are excluded. Populate all other
header bytes before calculating the header CRC.

The image parser must require a full 1024-byte header, a supported marker and
format, a valid header CRC, known flags and zero-filled reserved space. It must
check the expected board, slot and matching load address before permitting an
erase. The payload length must be nonzero and no larger than 392192 bytes;
validate lengths before accessing payload data. A complete packaged image has
exactly 1024 + payload size bytes before hardware write padding. Verify the
stored payload CRC before activation and again on boot.

The 64 reserved signature bytes provide capacity only. Version 1 has no signing
or signature verification. A future format must define verification and keys
before using that space. CRC checks detect corruption; they provide no
authentication. `protocol/image_parser.h` exposes the header parser and its
named rejection results. It checks the internal header format and CRC before
publishing decoded fields. Expected destination and application payload/startup
validation remain a separate slot-validation milestone. Host checks run with
`python3 tests/host/run_tests.py`.

The app must be linked to run from slot + 0x400. A and B use different addresses, so either build two binaries per release or make the app position-independent. Two builds is simpler.

## Size problem

The current VCU image is about 516 KB (Debug), 455 KB of which is the RTD sound (44.1 kHz stereo). That does not fit a 384 KB slot. Mono 22 kHz is about 114 KB.

## Boot rules

- Required: the bootloader checks the header and CRC of the active slot; if bad, it boots the other slot.
- Deferred: trial boot. The new slot gets N attempts, the app confirms once it is up, and the watchdog resets a hung app so the bootloader can fall back.
