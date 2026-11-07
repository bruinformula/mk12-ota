# Flash layout (VCU V2, STM32H725RGV3)

Single 1 MB bank, 8 sectors of 128 KB at 0x08000000.

| Sector | Address | Size | Use |
|---|---|---|---|
| S0 | 0x08000000 | 128 KB | Bootloader |
| S1-S3 | 0x08020000 | 384 KB | Slot A |
| S4-S6 | 0x08080000 | 384 KB | Slot B |
| S7 | 0x080E0000 | 128 KB | Metadata (active slot, boot attempts) |

These numbers go in `protocol/` as constants once someone writes it.

## Slot contents

Each slot starts with a 1 KB image header, then the app's vector table at slot + 0x400. 1 KB keeps the vector table aligned for VTOR (the H725 has more than 128 vectors, so it needs 1 KB alignment).

Suggested header fields (proposal, team to decide):

| Field | Size | Meaning |
|---|---|---|
| magic | 4 | Fixed value marking a valid header |
| header version | 2 | Format version |
| image size | 4 | App bytes after the header |
| image CRC32 | 4 | CRC of the app bytes |
| firmware version | 4 | major/minor/patch |
| build time | 4 | Unix seconds |
| load address | 4 | Where the app was linked (catches flashing an A build into slot B) |
| git hash | 12 | Short hash |
| header CRC32 | 4 | CRC of the fields above |

The app must be linked to run from slot + 0x400. A and B use different addresses, so either build two binaries per release or make the app position-independent. Two builds is simpler.

## Size problem

The current VCU image is about 516 KB (Debug), 455 KB of which is the RTD sound (44.1 kHz stereo). That does not fit a 384 KB slot. Mono 22 kHz is about 114 KB.

## Boot rules

- Required: the bootloader checks the header and CRC of the active slot; if bad, it boots the other slot.
- Deferred: trial boot. The new slot gets N attempts, the app confirms once it is up, and the watchdog resets a hung app so the bootloader can fall back.
