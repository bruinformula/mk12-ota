# Bootloader

STM32H725 bootloader in sector 0 (first 128 KB of flash).

## Making the project

Same tools as mk12-vcu: **STM32CubeIDE** with CubeMX 6.17 (the version mk12-vcu's `.ioc` uses).

1. CubeIDE > New STM32 Project > STM32H725RGVx. Name it `bootloader`, put it in this folder.
2. In the `.ioc`, turn on only what the bootloader needs:
   - RCC + clock tree (HSE crystal from the VCU V2 schematic)
   - FDCAN1 (PB8/PB9) at the bus bit rate, or FDCAN2 if OTA moves to CAN2
   - CRC (optional, hardware CRC32)
   - IWDG (later, for trial boot)
   - Leave out ADC, timers, audio, everything the app uses
3. Generate code. Commit the `.ioc` and the generated files together.
4. Edit the linker script (`STM32H725RGVX_FLASH.ld`): FLASH length 128K so the bootloader can't grow into slot A.

Write your code only inside `USER CODE BEGIN` / `USER CODE END` blocks, or in your own files under `Core/Src`. Regenerating from the `.ioc` deletes anything outside those blocks.

Keep the logic (slot choice, CRC checks, protocol state machine) in plain C files that don't call HAL, so `tests/host/` can build them on a laptop. Only the thin flash/CAN layer should use HAL.

## What it does

FDCAN receive, flash erase/write, slot choice with CRC fallback, jump to app, session timeout.

Reference: bootloader on the `can-flash` branch of mk12-daq-reference (used by bfr-cli). It is single slot, U5/L5 only, has no session timeout, and its stack range check rejects VCU images.

## Portable slot validation

`slot_validation.h` / `slot_validation.c` inspect a full-slot byte view using
the existing parser and CRC. The caller identifies A/B and supplies the expected
board ID. A report provides both the slot rejection reason and, for a bad header,
the parser result. Only `OTA_SLOT_OK` qualifies an image for boot selection.

Checks run in order: readable full-slot view, header, expected board/slot,
load address, payload length, payload CRC, stack pointer, reset-handler address.
The payload must contain at least eight bytes and fit the shared slot limit.
The reset vector must have its Thumb bit set, and its first two-byte instruction
must fit within the declared payload. Startup checks establish address
plausibility, not application correctness.

Stack policy follows the locally inspected VCU H725 branch
`origin/fix/h725-port-timers`, commit `e37898c`, root
`STM32H725RGVX_FLASH.ld`. DTCM, AXI, D2 and D3 data RAM are accepted. The initial
stack pointer must be eight-byte aligned, strictly above the region start and at
or below its end. This permits a descending stack to start at the top of RAM.
Review this policy when the production VCU linker configuration changes.

Run the host suite from the repository root with
`python3 tests/host/run_tests.py --sanitize`. Python-generated synthetic images
are inspected by the same C validator intended for hardware integration.

## Portable boot selection

`ota_boot_choose` in `boot_selection.h` validates both supplied slot views every
time. It returns the selected slot or recovery, together with each validation
report. Preference 0 tries A first; preference 1 tries B first. Any other value
represents a missing/invalid preference and defaults to A. A bad preferred slot
falls back to the other valid slot. Both bad selects recovery.

The caller supplies preference explicitly for this first host deliverable.
Persistent metadata and its power-loss behavior are subsequent work. On hardware,
the integration layer must supply views of the correct physical slots, use the
actual board ID, keep flash stable during inspection/handoff, and jump only after
a successful choice. Recovery selection is a returned decision; the hardware
bootloader must implement its CAN/recovery loop and ST-LINK access.
