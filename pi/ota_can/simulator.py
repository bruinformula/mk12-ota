"""In-memory virtual bootloader for tests. NEVER writes MCU flash.

This module implements ONLY DemoProtocol, not the existing bfr-cli protocol.
It deliberately acknowledges duplicates so lost ACKs can be retried safely.
"""

from collections.abc import Iterable
from threading import Event
import zlib
import can

from .protocol import DemoProtocol


class SimulatedBootloader:
    """Receive demo BEGIN/DATA/FINISH commands over virtual CAN.

    drop_ack_once_for: {(opcode, seq), ...} accepts the command but drops the
        first ACK; the host must retry, and the receiver must deduplicate.
    busy_once_for: {(opcode, seq), ...} responds BUSY once without processing.
    """

    ERR_STATE = 1
    ERR_SEQUENCE = 2
    ERR_SIZE = 3
    ERR_SLOT = 4
    ERR_CRC = 5
    ERR_INCOMPLETE = 6
    ERR_FORMAT = 7

    def __init__(
        self,
        bus: can.BusABC,
        *,
        active_slot: int = 0,
        max_size: int = 300 * 1024,
        drop_ack_once_for: Iterable[tuple[int, int]] = (),
        busy_once_for: Iterable[tuple[int, int]] = (),
    ) -> None:
        from can.interfaces.virtual import VirtualBus

        if not isinstance(bus, VirtualBus):
            raise ValueError("SimulatedBootloader requires python-can VirtualBus")
        if active_slot not in (0, 1):
            raise ValueError("active_slot must be 0 or 1")
        self.bus = bus
        self.proto = DemoProtocol()
        self.active_slot = active_slot
        self.max_size = max_size
        self.drop_ack_once_for = set(drop_ack_once_for)
        self.busy_once_for = set(busy_once_for)
        self._dropped = set()
        self._busy_sent = set()
        self.expected_size: int | None = None
        self.target_slot: int | None = None
        self.buffer = bytearray()
        self.next_sequence = 0
        self.completed_image: bytes | None = None
        self.completed_crc32: int | None = None
        self.accepted_blocks = 0
        self.duplicate_blocks = 0

    def _reply(self, kind: int, opcode: int, sequence: int, error: int = 0) -> None:
        key = (opcode, sequence)
        if kind == self.proto.RSP_ACK and key in self.drop_ack_once_for and key not in self._dropped:
            self._dropped.add(key)
            return  # Simulate a lost application ACK after processing a command.
        data = bytes([kind, opcode]) + sequence.to_bytes(3, "little")
        if kind == self.proto.RSP_NACK:
            data += bytes([error])
        self.bus.send(
            can.Message(
                arbitration_id=self.proto.response_id,
                data=data,
                is_extended_id=False,
            )
        )

    def _ack(self, opcode: int, sequence: int = 0) -> None:
        self._reply(self.proto.RSP_ACK, opcode, sequence)

    def _nack(self, opcode: int, sequence: int, code: int) -> None:
        self._reply(self.proto.RSP_NACK, opcode, sequence, code)

    def receive_one(self, timeout: float = 0.1) -> bool:
        """Process one available CAN message; return False on receive timeout."""
        msg = self.bus.recv(timeout=timeout)
        if msg is None:
            return False
        if (
            msg.arbitration_id != self.proto.request_id
            or msg.is_extended_id
            or msg.is_fd
            or msg.is_error_frame
            or msg.is_remote_frame
        ):
            return True  # Other nodes' messages do not belong to us.
        data = bytes(msg.data)
        if not data:
            return True
        cmd = data[0]
        seq = int.from_bytes(data[1:4], "little") if cmd == self.proto.CMD_DATA and len(data) >= 4 else 0
        key = (cmd, seq)
        if key in self.busy_once_for and key not in self._busy_sent:
            self._busy_sent.add(key)
            self._reply(self.proto.RSP_BUSY, cmd, seq)
            return True

        if cmd == self.proto.CMD_BEGIN:
            if len(data) != 6:
                self._nack(cmd, 0, self.ERR_FORMAT)
                return True
            size = int.from_bytes(data[1:5], "little")
            slot = data[5]
            if slot not in (0, 1) or slot == self.active_slot:
                self._nack(cmd, 0, self.ERR_SLOT)
                return True
            if size == 0 or size > self.max_size:
                self._nack(cmd, 0, self.ERR_SIZE)
                return True
            # BEGIN is idempotent when retransmitted with the SAME metadata.
            if self.expected_size is not None and self.completed_image is None:
                if size == self.expected_size and slot == self.target_slot:
                    self._ack(cmd)
                else:
                    self._nack(cmd, 0, self.ERR_STATE)
                return True
            self.expected_size = size
            self.target_slot = slot
            self.buffer.clear()
            self.next_sequence = 0
            self.completed_image = None
            self.completed_crc32 = None
            self.accepted_blocks = 0
            self.duplicate_blocks = 0
            self._ack(cmd)
            return True

        if cmd == self.proto.CMD_DATA:
            if len(data) < 5 or len(data) > 8:
                self._nack(cmd, seq, self.ERR_FORMAT)
                return True
            if self.expected_size is None or self.completed_image is not None:
                self._nack(cmd, seq, self.ERR_STATE)
                return True
            chunk = data[4:]
            if seq < self.next_sequence:
                # Retry of an already stored block. ACK again, without writing twice.
                offset = seq * self.proto.chunk_size
                correct_length = min(self.proto.chunk_size, self.expected_size - offset)
                if (
                    len(chunk) == correct_length
                    and bytes(self.buffer[offset : offset + correct_length]) == chunk
                ):
                    self.duplicate_blocks += 1
                    self._ack(cmd, seq)
                else:
                    self._nack(cmd, seq, self.ERR_SEQUENCE)
                return True
            if seq != self.next_sequence:
                self._nack(cmd, seq, self.ERR_SEQUENCE)
                return True
            if len(self.buffer) + len(chunk) > self.expected_size:
                self._nack(cmd, seq, self.ERR_SIZE)
                return True
            if len(chunk) != min(self.proto.chunk_size, self.expected_size - len(self.buffer)):
                self._nack(cmd, seq, self.ERR_SIZE)
                return True
            self.buffer.extend(chunk)
            self.next_sequence += 1
            self.accepted_blocks += 1
            self._ack(cmd, seq)
            return True

        if cmd == self.proto.CMD_FINISH:
            if len(data) != 5:
                self._nack(cmd, 0, self.ERR_FORMAT)
                return True
            expected_crc = int.from_bytes(data[1:5], "little")
            if self.completed_image is not None:
                # Lost FINISH ACK: recognize a repeated verification request.
                if expected_crc == self.completed_crc32:
                    self._ack(cmd)
                else:
                    self._nack(cmd, 0, self.ERR_CRC)
                return True
            if self.expected_size is None:
                self._nack(cmd, 0, self.ERR_STATE)
                return True
            if len(self.buffer) != self.expected_size:
                self._nack(cmd, 0, self.ERR_INCOMPLETE)
                return True
            calculated = zlib.crc32(self.buffer) & 0xFFFFFFFF
            if expected_crc != calculated:
                self._nack(cmd, 0, self.ERR_CRC)
                return True
            self.completed_image = bytes(self.buffer)
            self.completed_crc32 = calculated
            self._ack(cmd)
            return True

        self._nack(cmd, 0, self.ERR_FORMAT)
        return True

    def serve_until(self, stop_event: Event) -> None:
        """Call from a dedicated thread (VirtualBus is same-process only)."""
        while not stop_event.is_set():
            self.receive_one(timeout=0.02)
