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
