# BFR CLI Classic CAN integration — what changed

The reference is the uploaded BFR CLI Python source (`run_can_flash`): `CMD_STREAM_HEADER = 0x09`, followed by a 4-byte little-endian offset and a 1-byte block length, then `CMD_STREAM_DATA = 0x0A` followed by 1–7 firmware bytes per CAN frame. The existing DAQ CLI uses 96-byte blocks and receives an application ACK after the header and after the entire block. It defines `CMD_ACK=0x06` and `CMD_NACK=0x15`.

## Files in this patch

- `pi/ota_can/bfr_cli_protocol.py` — real DAQ opcodes, strictly bounded frame encoders, response matching. **Not** a production VCU adapter.
- `pi/ota_can/bfr_cli_stream.py` — separate, virtual-bus-only 96-byte streaming client; preserves pacing on every CAN frame. No unsafe retries.
- `pi/ota_can/bfr_cli_simulator.py` — virtual receiver of confirmed DAQ Classic CAN stream.
- `examples/demo_bfr_classic_virtual.py` — 203-byte virtual transfer -> three acknowledged blocks.
- `tests/test_bfr_cli_classic.py` — five additional tests for encodings, filtering, unsupported verification, full transfer.

The original `client.py`, `transport.py`, `protocol.py`, `simulator.py`, `firmware.py`, `rate_limiter.py` and original examples/tests are deliberately **unchanged**; they continue to exercise the original demo protocol. The new BFR CLI stream is an independent adapter, not a drop-in replacement for the demo `ProtocolCodec`, since one-ACK-per-frame vs block-ACK protocols have different lifecycles.

## Run

From the repository root after activating your venv:

```bash
python -m pip install -e .
python examples/demo_bfr_classic_virtual.py
python -m unittest discover -s tests -p 'test_*.py' -v
```

Expected demo footer:

```
Block 1/3 ACKed
Block 2/3 ACKed
Block 3/3 ACKed
PASS: 203 bytes received in 3 blocks (virtual CAN ONLY)
NOT FLASHED: erase, CRC verify, slots and activation are NOT implemented
```

## Still TBD — do not enable physical CAN flashing

1. VCU-specific request/response CAN IDs (DAQ's DVCU IDs 0x012/0x013 do not identify the main VCU).
2. VCU update-mode request/confirm and **VCU_IDLE / stopped motor** safety guard.
3. Inactive-slot selection, erase format, erase ACK and rollback, flash memory limits and offsets. The DAQ CLI's `0x08008000` application address must not be copied.
4. Classic CAN CRC verification format: CLI builds `[0x05]+size:u32+crc:u32`, **9 bytes** and therefore cannot be sent as one Classic CAN frame. VCU bootloader team must supply a new encoding.
5. Reply correlation for stream block ACKs and idempotent block retry semantics (DAq ACK generally names opcode but lacks block offset). Without bootloader agreement, timeout aborts rather than resending a potentially already-written block.
6. Validate bus-load limits with the actual shared vehicle bus; pacing only estimates this host's contribution.

**Do not run `bfr can-flash` on the MK12 VCU with DAQ defaults.**
