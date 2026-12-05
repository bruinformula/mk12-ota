# MK12 OTA Workstream 4 — CAN protocol spec (DRAFT)

**Status: NOT AGREED / SIMULATION ONLY. No real VCU flashing.**

This draft is the written interface contract for Workstreams 1 (VCU bootloader),
4 (host Python library), and 5 (Pi service). It distinguishes *team requirements*
from *invented demo bytes*. All `TBD_BFR_CLI` items require the existing
`bfr-cli` source, the real VCU CAN DBC, and agreement with the bootloader team.

## Requirements inherited from OTA Updates Team Plan

- R13: Classic CAN at **500 kbit/s**, every block acknowledged/retried; bus and
  bitrate are settings (not hardcoded). Support Pi interfaces (SocketCAN or
  adapter) after bench validation.
- R14: OTA transmissions must not starve other traffic; enforce a configurable
  bus-load budget and verify other frames' timing on the actual bus.
- VCU must accept an update request only from a safe application state;
  update-mode entry is two-step request/confirm, not a broadcast reset.
- Use existing **bfr-cli opcodes and block format** wherever possible, adding
  slot-aware operations for VCU. Don't commit guessed CAN IDs/opcodes.
- Slot erase must refuse the active slot; firmware acceptance/activation must
  follow the real bootloader's image header/CRC and slot-state rules.

## Actual production protocol: open decisions

| Field | Status | Action / owner |
|---|---|---|
| Request and response CAN identifiers | `TBD_BFR_CLI / DBC` | Agree unique VCU pair; confirm arbitration priorities |
| 11-bit vs 29-bit IDs | `TBD_BFR_CLI` | Read existing CAN transport |
| Request/response command encoding | `TBD_BFR_CLI` | Copy actual CLI definitions |
| Firmware chunk numbering, size, ordering | `TBD_BFR_CLI` | Match current bootloader block format |
| BEGIN/ERASE/WRITE/VERIFY/ACTIVATE commands | `TBD_BFR_CLI + VCU` | Coordinate W1/W2/W4/W5 |
| Bootloader ACK/NACK/BUSY payloads | `TBD_BFR_CLI` | Specify error and busy retry semantics |
| ACK timeout and retry limits | `TBD_BFR_CLI + W1` | Bench measure and agree policy |
| Session/transaction identification | `TBD_BFR_CLI` | Avoid accepting stale ACKs across sessions |
| Firmware CRC algorithm, header, covered bytes | `TBD_BFR_CLI + W2` | Must match MCU implementation exactly |
| Image maximum size and inactive-slot selection | `TBD_VCU_SLOTS` | Validate linker/memory layout |
| Update-mode state, start/confirm sequence | `TBD_VCU_SAFETY` | Must reject moving/drive-enabled vehicle |
| Post-transfer verification/activation/reboot | `TBD_VCU_SLOTS` | Never activate before validation |
| CAN load threshold and validation test | `TBD_W4/W6` | Measure actual bus traffic and latency |

## Simulation-only wire format (NOT bfr-cli)

The demo codec (`ota_can.protocol.DemoProtocol`) chooses arbitrary IDs 0x300
(request) and 0x301 (response). Both are 11-bit Classic CAN IDs, used **only**
on `python-can` `VirtualBus`. Do not deploy these IDs on a car.

All integers are little-endian in this invented example:

| Direction | Command | Data bytes (max 8 total) |
|---|---|---|
| Pi -> demo bootloader | BEGIN `0x10` | `[10, image_size:u32, inactive_slot:u8]` (6 bytes) |
| Pi -> demo bootloader | DATA `0x11` | `[11, seq:u24, firmware:1..4 bytes]` (5–8 bytes) |
| Pi -> demo bootloader | FINISH `0x12` | `[12, crc32:u32]` (5 bytes) |
| Bootloader -> Pi | ACK `0xA0` | `[A0, requested_opcode:u8, seq:u24]` (5 bytes) |
| Bootloader -> Pi | BUSY `0xA2` | `[A2, requested_opcode:u8, seq:u24]` (5 bytes) |
| Bootloader -> Pi | NACK `0xA1` | `[A1, requested_opcode:u8, seq:u24, error:u8]` (6 bytes) |

`BEGIN` and `FINISH` use sequence 0. `DATA` begins with sequence 0 and
increments once per block. Chunk size of four supports 24-bit sequence numbers,
but is **not** the actual bfr-cli block size. Only `VirtualBus` is permitted.

### Demo bootloader error codes — NOT real error codes

| Code | Meaning |
|---|---|
| 1 | Wrong state |
| 2 | Wrong/out-of-order sequence |
| 3 | Image size/chunk-size invalid |
| 4 | Invalid or active slot |
| 5 | CRC mismatch |
| 6 | Incomplete image |
| 7 | Malformed command |

### Demo transfer state machine

1. Host loads a **nonempty** `.bin` and checks configurable maximum size.
2. Host sends BEGIN with image byte count and inactive target slot, waits ACK.
3. Host sends DATA in increasing sequence order, each retried on missing ACK.
4. Receiver ACKs identical duplicate blocks without appending data twice.
5. Host sends FINISH containing CRC32 (zlib/IEEE) when every DATA ACK arrived.
6. Receiver checks **exact** size and computed CRC before FINISH ACK.
7. No reset, slot activation, physical flash or vehicle update mode occurs.

Timeouts use an absolute `time.monotonic()` deadline. Unrelated frames do not
extend the wait. `max_retries=3` means **up to four transmissions** of each
command. A NACK is fatal in this demo. BUSY delays and retries are bounded;
production BUSY behavior needs agreement with the actual bootloader.

## Load budget and limitations

`CanRateLimiter` uses a conservative estimated Classic CAN frame bit length
including stuff-bit allowance; it reserves **one expected VCU reply** for each
Pi request and each retry. It spaces calls to `bus.send()` to keep the estimated
OTA request+reply share below the configured fraction. For example,
`max_load=0.10` corresponds to an estimated 10% budget on 500 kbit/s CAN.

**NOT a hard guarantee**: adapter buffers, frame arbitration, hardware CAN
retries, unrelated traffic, actual bit stuffing and scheduler delays aren't
observable with this estimator. Physical CAN tests must measure bus load and
critical message latency while updating. Reserve extra headroom and prefer a
separate CAN2 bus for update traffic if the team approves.

## Safety and integration gate

The current library will reject `DemoProtocol` on physical CAN interfaces and
`BfrCliProtocol()` raises `IncompleteProtocolError`. This is intentional.

Before enabling real updates, implement real codec, host-side image checks,
VCU safety handshake, inactive-slot erase/write/verify, activation, rollback,
session handling and hardware-in-loop tests. The bootloader must enforce safety
independently of the Pi; CRC is not cryptographic authentication.
