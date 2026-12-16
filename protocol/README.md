# protocol

Shared C headers. The bootloader and vcu-lib both include these, so they can't disagree.

- Flash layout constants (from `docs/flash-layout.md`)
- Draft image header byte layout (`image_header.h`, specified in `docs/flash-layout.md`)
- Command and status codes (from `docs/protocol.md`)
- CRC32 (must match Python's `zlib.crc32` so the Pi and the STM32 agree)

Plain C, no HAL, so it also builds on a laptop for tests.
