# CAN OTA protocol (draft)

Nothing here is final. To decide:

- **Bus.** The Pi's MCP2518FD is on CAN1 (drive-critical). Options: flash over CAN1 only when the car is not driving, or add a USB-CAN adapter to CAN2 (J2 pins 24/25).
- **CAN IDs.** Must not clash with the inverter (offset 0xA0), BMS, DAQ, or the DBC. Check the DBC before picking.
- **Classic CAN or CAN FD.** Both ends support FD (FDCAN on the H725, MCP2518FD on the Pi). FD with 64-byte frames is about 8x fewer frames.

## Flow

1. Pi asks the app to reboot into the bootloader (ENTER_BOOTLOADER). The app only accepts this when the car is safe (not ready-to-drive, inverter disabled).
2. Bootloader answers PING with its version and the active slot.
3. Pi sends BEGIN with image size and CRC. Bootloader erases the inactive slot.
4. Pi sends DATA chunks with offsets; bootloader acks each block.
5. Pi sends END. Bootloader checks the CRC of the written image, then marks the slot pending.
6. REBOOT. The new app confirms itself after it is running.

The bootloader drops back to booting the app if no command arrives for a timeout (bfr-cli's bootloader has none; add one).

Command and status codes will go in `protocol/`.

## Implemented host image and slot contract

The current draft stored-image format is specified in `docs/flash-layout.md`
and `protocol/image_header.h`. Header CRC covers the first 1020 header bytes;
payload CRC covers exactly the declared application bytes after the 1024-byte
header. Both use the Python `zlib.crc32` convention. Transfer command CRC coverage
must be reconciled with this distinction during CAN integration.

Portable parsing and slot validation run on fake flash with
`python3 tests/host/run_tests.py --sanitize`. The boot selector accepts a caller-
supplied A/B preference, validates both slots and falls back to the other valid
image. An invalid/missing preference tries A first. Both invalid selects recovery.
These are read-only decisions; persistent preference storage, transfer command
integration and the hardware recovery loop are later work. This section records
the implemented host contract while the wire-command draft above awaits review.
