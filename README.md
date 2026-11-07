# mk12-ota

Over-the-air firmware updates for the MK12 VCU V2 board: the onboard Raspberry Pi CM5 flashes the STM32H725 over CAN.

Status: structure only. Each folder's README says what goes in it. No code yet.

## Hardware (VCU V2)

| Part | Number | Notes |
|---|---|---|
| VCU MCU | STM32H725RGV3 | 1 MB flash, 8 x 128 KB sectors |
| Pi | Raspberry Pi CM5 (variant not chosen) | Suggested CM5104032 (Wi-Fi, 4 GB RAM, 32 GB eMMC). The microSD slot only works with a Lite (xxx000) variant |
| Pi CAN controller | MCP2518FDT-E/SL (U15) | SPI to the CM5. Crystal is ABM8AIG-8.000MHZ: confirm with electrical (MCP2518FD normally uses 4/20/40 MHz) |
| CAN transceivers | MCP2562FD-E/SN | U4 (Pi), U5 (VCU CAN1), U6 (VCU CAN2) |
| Debug | Onboard ST-LINK (U2), USB-C J5 | Pi USB-C J6 to J5 gives an SWD recovery path |

The Pi's CAN controller is on CAN1, the drive-critical bus. See `docs/pi-setup.md`.

## Layout

| Folder | What goes here |
|---|---|
| `docs/` | Protocol, flash layout, Pi setup. Write these first |
| `protocol/` | Shared C headers: image header, flash layout, command codes, CRC. Used by the bootloader and vcu-lib |
| `bootloader/` | STM32CubeIDE project for the bootloader in sector 0 |
| `vcu-lib/` | Small library mk12-vcu pulls in: enter-bootloader command, confirm good boot |
| `pi/` | Python flasher and update service for the CM5 |
| `tools/` | Laptop scripts, e.g. the image packer |
| `tests/host/` | C tests for bootloader logic, built on a laptop |
| `tests/pi/` | Python tests for the flasher and packer |
| `tests/e2e/` | Pi flasher against the bootloader over a virtual CAN bus |

## Schedule

Target: done by week 2 of winter quarter (mid-January 2027).

| By | Done |
|---|---|
| Nov 14 | Decisions: CAN bus and IDs, classic CAN or FD, CM5 variant, sound size |
| End of fall | Bootloader and Pi flasher working against each other on a laptop (virtual CAN), with CRC fallback |
| Winter break | Running on a real VCU V2 with a CM5 |
| Week 2 winter | In mk12-vcu, full update done on the car |

In scope: A/B slots, CRC fallback, session timeout, safe-state check. Deferred: trial boot with watchdog recovery, image signing, Wi-Fi/4G delivery.
