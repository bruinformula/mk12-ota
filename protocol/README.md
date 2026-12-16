# protocol

Shared C headers. The bootloader and vcu-lib both include these, so they can't disagree.

- Flash layout constants (from `docs/flash-layout.md`)
- Draft image header byte layout (`image_header.h`, specified in `docs/flash-layout.md`)
- Header parser (`image_parser.h` / `image_parser.c`) with named rejection results and decoded fields
- Command and status codes (from `docs/protocol.md`)
- CRC32 (`crc32.h` / `crc32.c`, matching Python's `zlib.crc32`, including incremental updates)

Plain C, no HAL, so it also builds on a laptop for tests.
