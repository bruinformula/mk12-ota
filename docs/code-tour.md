# Code tour: Workstream 4 host library

This guide explains the code paths that are easy to miss when reading the source.
It is intended to accompany the inline Python docstrings/comments.

## 1. Input: `FirmwareImage` (`firmware.py`)

`FirmwareImage.from_file(path)` checks the configured size ceiling and reads
raw bytes. `chunks(size)` yields a zero-based block number and up to `size`
bytes of data. The last chunk is **not padded**, so the receiver must use
image size and frame length to know precisely how many bytes it contains.
The example computes a zlib CRC32; production CRC rules are TBD_BFR_CLI.

## 2. Wire format: `ProtocolCodec` (`protocol.py`)

The **encoder** produces `can.Message` objects. The **decoder** returns
`Reply(ACK | NACK | BUSY)` or `None` for a frame that does not match the
outstanding operation/sequence. This isolation means that retries and rate
limiting do not need to understand the byte layout.

`DemoProtocol` defines arbitrary opcodes and IDs and uses four firmware bytes
per frame. It is test-only. `BfrCliProtocol` intentionally raises until the
existing CLI code has been inspected. The production format **must not** be
derived by copying `DemoProtocol` constants.

## 3. Pacing: `CanRateLimiter` (`rate_limiter.py`)

`send()` estimates the number of *wire* bits for both the outgoing CAN frame
and one optional reply. It divides that number by `(bitrate * max_load)` to
calculate the minimum gap between submissions. A monotonic clock prevents
system wall-clock changes from changing intervals. A lock serializes calls.

The model reserves capacity for VCU reply traffic. This is more conservative
than the earlier 130-bit/2.6-ms learning example, and the interval varies with
message length. The driver may queue frames; a monotonic timestamp in Python
is not a bus-wire timestamp. **An actual CAN analyzer is necessary for R14.**

## 4. Reliability: `ReliableTransport.request()` (`transport.py`)

1. Run request through the limiter (including retries).
2. Set an **absolute** ACK deadline with `time.monotonic()`.
3. Call `bus.recv(timeout=remaining)` repeatedly.
4. Decode each frame; ignore unrelated IDs, sequences, opcodes, and formats.
5. ACK returns success. NACK raises immediately. BUSY waits a short configured
   delay, then retransmits. Missing ACK also triggers retry.
6. After `max_retries+1` attempts, raise an error. Never silently return
   success merely because `bus.send()` returned.

An actual CAN hardware ACK is not the same as the application-level ACK.
Only one consumer should call `recv()` on a bus during a transfer. The real
bootloader must treat retries and duplicate commands idempotently.

## 5. Orchestration: `OtaClient` (`client.py`)

`transfer_file()` reads a binary file, then `transfer_image()` sends:

```text
BEGIN(image size, inactive target slot) -> ACK
DATA(sequence=0, up to 4 bytes)       -> ACK
DATA(sequence=1, up to 4 bytes)       -> ACK
...
FINISH(crc32)                         -> ACK
```

The client reports progress only **after each DATA ACK**. If any command
fails, the exception stops the transfer; `FINISH` is not sent. It does not
reboot or activate the firmware. This demo state machine is not necessarily
the order required by `bfr-cli` or the actual VCU.

## 6. Receiver: `SimulatedBootloader` (`simulator.py`)

The simulator processes CAN frames in a separate thread. It stores firmware
bytes in a `bytearray`, rejects unsafe slot selection in the model, ACKs
identical duplicate blocks without appending them twice, and verifies length
and CRC32 at FINISH. `drop_ack_once_for` and `busy_once_for` inject faults.

It does **not** model STM32 flash writes, interruptions, arbitration, flash
slot metadata, real-time safety states, or CAN physical timing. Those are
responsibilities for later integration and hardware/bootloader tests.

## 7. Where to integrate bfr-cli

Implement a new `ProtocolCodec` in `bfr_cli_protocol.py` using the actual
CLI's command IDs, payload encoding and response format. Then coordinate
higher-level update-mode and slot handshakes with the bootloader team.
Do not enable real flash operations until requirements R4–R8, R13–R14 and
relevant test requirements are validated. This is not just replacing two CAN
IDs; the update state machine may need to change substantially.
