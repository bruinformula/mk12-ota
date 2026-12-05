"""CAN wire-format interface and an explicit *simulation-only* implementation.

DO NOT copy DemoProtocol's opcodes or IDs to a real VCU. Implement bfr-cli's
actual command/response framing in bfr_cli_protocol.py once available.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
import can


class Operation(Enum):
    BEGIN = "begin"
    DATA = "data"
    FINISH = "finish"


class ReplyKind(Enum):
    ACK = "ack"
    NACK = "nack"
    BUSY = "busy"


@dataclass(frozen=True)
class Reply:
    kind: ReplyKind
    error_code: int = 0


class ProtocolCodec(ABC):
    """A protocol describes *bytes*, not CAN transport/retry policy."""

    simulation_only: bool = False
    request_id: int
    response_id: int
    is_extended_id: bool = False
    chunk_size: int
    max_sequence: int
    # Used by the rate limiter to reserve capacity for one reply per frame.
    max_reply_bytes: int

    @abstractmethod
    def encode_begin(self, image_size: int, slot: int) -> can.Message:
        ...

    @abstractmethod
    def encode_data(self, sequence: int, chunk: bytes) -> can.Message:
        ...

    @abstractmethod
    def encode_finish(self, image_crc32: int) -> can.Message:
        ...

    @abstractmethod
    def parse_reply(
        self, message: can.Message, operation: Operation, sequence: int
    ) -> Reply | None:
        """Return None for unrelated, stale, malformed, or wrong-opcode frames."""


class DemoProtocol(ProtocolCodec):
    """Invented framing for virtual-bus integration tests ONLY.

    IDs and opcodes are deliberately tagged DEMO; NOT bfr-cli or VCU values.

    REQUEST CAN ID 0x300 (DEMO PLACEHOLDER):
      BEGIN  [0x10, size:u32 little endian, slot:u8]
      DATA   [0x11, sequence:u24 little endian, <=4 firmware bytes]
      FINISH [0x12, crc32:u32 little endian]

    RESPONSE CAN ID 0x301 (DEMO PLACEHOLDER):
      ACK    [0xA0, request_opcode, sequence:u24 little endian]
      BUSY   [0xA2, request_opcode, sequence:u24 little endian]
      NACK   [0xA1, request_opcode, sequence:u24 little endian, error:u8]

    BEGIN and FINISH have sequence zero. Stop-and-wait + distinct request
    opcodes separates their acknowledgments. No session ID; real design TBD.
    """

    simulation_only = True
    request_id = 0x300  # TBD_BFR_CLI: never use on physical bus
    response_id = 0x301  # TBD_BFR_CLI: never use on physical bus
    chunk_size = 4
    max_sequence = (1 << 24) - 1
    max_reply_bytes = 6  # worst case NACK frame

    CMD_BEGIN = 0x10  # DEMO only
    CMD_DATA = 0x11  # DEMO only
    CMD_FINISH = 0x12  # DEMO only
    RSP_ACK = 0xA0  # DEMO only
    RSP_NACK = 0xA1  # DEMO only
    RSP_BUSY = 0xA2  # DEMO only

    _OPCODES = {
        Operation.BEGIN: CMD_BEGIN,
        Operation.DATA: CMD_DATA,
        Operation.FINISH: CMD_FINISH,
    }

    def _frame(self, payload: bytes) -> can.Message:
        if len(payload) > 8:
            raise ValueError("Classic CAN data field exceeds 8 bytes")
        return can.Message(
            arbitration_id=self.request_id,
            is_extended_id=False,
            data=payload,
        )

    def encode_begin(self, image_size: int, slot: int) -> can.Message:
        if not 0 < image_size <= 0xFFFFFFFF:
            raise ValueError("Image size must fit in u32 and be nonzero")
        if slot not in (0, 1):
            raise ValueError("DEMO only supports slots 0 and 1")
        return self._frame(bytes([self.CMD_BEGIN]) + image_size.to_bytes(4, "little") + bytes([slot]))

    def encode_data(self, sequence: int, chunk: bytes) -> can.Message:
        if not 0 <= sequence <= self.max_sequence:
            raise ValueError("Sequence out of range")
        if not 1 <= len(chunk) <= self.chunk_size:
            raise ValueError("Firmware chunk has invalid size")
        return self._frame(
            bytes([self.CMD_DATA]) + sequence.to_bytes(3, "little") + chunk
        )

    def encode_finish(self, image_crc32: int) -> can.Message:
        if not 0 <= image_crc32 <= 0xFFFFFFFF:
            raise ValueError("CRC32 out of range")
        return self._frame(bytes([self.CMD_FINISH]) + image_crc32.to_bytes(4, "little"))

    def parse_reply(
        self, message: can.Message, operation: Operation, sequence: int
    ) -> Reply | None:
        if (
            message.arbitration_id != self.response_id
            or message.is_extended_id != self.is_extended_id
            or message.is_fd
            or message.is_error_frame
            or message.is_remote_frame
        ):
            return None
        data = bytes(message.data)
        if len(data) not in (5, 6):
            return None
        if data[1] != self._OPCODES[operation]:
            return None
        if int.from_bytes(data[2:5], "little") != sequence:
            return None
        if data[0] == self.RSP_ACK and len(data) == 5:
            return Reply(ReplyKind.ACK)
        if data[0] == self.RSP_BUSY and len(data) == 5:
            return Reply(ReplyKind.BUSY)
        if data[0] == self.RSP_NACK and len(data) == 6:
            return Reply(ReplyKind.NACK, data[5])
        return None
