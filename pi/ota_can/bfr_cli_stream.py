"""Virtual-CAN-only streaming prototype matching the DAQ CLI frame format.

This deliberately transmits NO erase, verify, activate or reboot commands.
It does not perform real flashing and MUST NOT be used on a physical CAN bus.
"""
import math
import time

from can.interfaces.virtual import VirtualBus

from .bfr_cli_protocol import (BfrCliProtocol, CMD_STREAM_HEADER,
                               CMD_STREAM_DATA, CLASSIC_BLOCK_SIZE,
                               CLASSIC_DATA_BYTES)
from .errors import AcknowledgementTimeout, RemoteRejected, UnsafeProtocolError
from .firmware import FirmwareImage
from .rate_limiter import CanRateLimiter


class BfrClassicStream:
    def __init__(self, bus, codec: BfrCliProtocol, limiter: CanRateLimiter,
                 *, ack_timeout: float = 1.0):
        if not isinstance(bus, VirtualBus):
            raise UnsafeProtocolError('BFR CLI streaming prototype is virtual-CAN-only')
        if ack_timeout <= 0:
            raise ValueError('ack_timeout must be positive')
        self.bus, self.codec, self.limiter = bus, codec, limiter
        self.ack_timeout = ack_timeout

    def _wait_reply(self, opcode: int):
        deadline = time.monotonic() + self.ack_timeout
        while (left := deadline - time.monotonic()) > 0:
            msg = self.bus.recv(timeout=left)
            if msg is None:
                break
            reply = self.codec.decode_reply(msg, opcode)
            if reply is None:
                continue
            if not reply.acknowledged:
                # The CLI does not define general NACK byte semantics.
                raise RuntimeError(f'NACK for opcode 0x{opcode:02X}: {reply.payload.hex()}')
            return reply
        raise AcknowledgementTimeout(f'No ACK for opcode 0x{opcode:02X}')

    def transfer(self, image: FirmwareImage, on_progress=None) -> int:
        """Send confirmed STREAM_HEADER/STREAM_DATA frames; return block count.

        No retry on lost block ACK: bootloader duplicate-block semantics are
        NOT yet confirmed. Fail safely rather than risking a double write.
        """
        total_blocks = math.ceil(image.size / CLASSIC_BLOCK_SIZE)
        for block_num, offset in enumerate(range(0, image.size, CLASSIC_BLOCK_SIZE), start=1):
            block = image.data[offset:offset + CLASSIC_BLOCK_SIZE]
            self.limiter.send(self.bus, self.codec.stream_header(offset, len(block)),
                              expected_reply_bytes=8)
            self._wait_reply(CMD_STREAM_HEADER)
            for start in range(0, len(block), CLASSIC_DATA_BYTES):
                chunk = block[start:start + CLASSIC_DATA_BYTES]
                self.limiter.send(self.bus, self.codec.stream_data(chunk))
            self._wait_reply(CMD_STREAM_DATA)
            if on_progress:
                on_progress(block_num, total_blocks)
        return total_blocks
