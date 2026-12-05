"""Wire-level Classic CAN frames extracted from the existing BFR DAQ CLI.

This is NOT an agreed MK12 VCU production protocol. The VCU request/response
IDs, safety handshake, target slot and Classic CAN verification remain TBD.
Use this codec only with virtual CAN while those details are unresolved.
"""

from dataclasses import dataclass
import can

# Existing bfr-cli DAQ command opcodes (not invented).
CMD_ENTER_BOOTLOADER = 0x01
CMD_PING = 0x02
CMD_ERASE_APP = 0x03
CMD_WRITE_DATA = 0x04  # CLI uses this for CAN-FD, not Classic CAN stream
CMD_VERIFY = 0x05
CMD_ACK = 0x06
CMD_JUMP_APP = 0x07
CMD_MODE_NEGOTIATE = 0x08
CMD_STREAM_HEADER = 0x09
CMD_STREAM_DATA = 0x0A
CMD_NACK = 0x15

CLASSIC_BLOCK_SIZE = 96
CLASSIC_DATA_BYTES = 7


@dataclass(frozen=True)
class BfrReply:
    acknowledged: bool
    command: int
    payload: bytes  # Extra bytes have command-specific meanings; not universally a status.


class BfrCliProtocol:
    """Encode known DAQ frames and match replies on a **virtual** bus.

    IDs must be explicitly supplied: existing DAQ board IDs MUST NOT be
    assumed to belong to the MK12 VCU. In particular, DAQ 'dvcu' != VCU.
    This class intentionally does NOT implement the earlier ProtocolCodec
    BEGIN/DATA/FINISH interface: the DAQ protocol has a different lifecycle.
    """

    def __init__(self, request_id: int, response_id: int):
        if not (0 <= request_id <= 0x7FF and 0 <= response_id <= 0x7FF):
            raise ValueError('Classic CAN standard IDs must fit in 11 bits')
        if request_id == response_id:
            raise ValueError('Request and response IDs must differ')
        self.request_id = request_id
        self.response_id = response_id

    def frame(self, payload: bytes) -> can.Message:
        if not (1 <= len(payload) <= 8):
            raise ValueError('Classic CAN frame requires 1..8 bytes')
        return can.Message(arbitration_id=self.request_id, data=payload,
                           is_extended_id=False, is_fd=False)

    def ping(self) -> can.Message:
        return self.frame(bytes([CMD_PING, 0, 0, 0]))

    def stream_header(self, offset: int, length: int) -> can.Message:
        if not 0 <= offset <= 0xFFFFFFFF:
            raise ValueError('Offset must fit in four bytes')
        if not 1 <= length <= CLASSIC_BLOCK_SIZE:
            raise ValueError('Block length must be 1..96')
        return self.frame(bytes([CMD_STREAM_HEADER]) + offset.to_bytes(4, 'little') + bytes([length]))

    def stream_data(self, chunk: bytes) -> can.Message:
        if not 1 <= len(chunk) <= CLASSIC_DATA_BYTES:
            raise ValueError('Data frame contains 1..7 firmware bytes')
        return self.frame(bytes([CMD_STREAM_DATA]) + bytes(chunk))

    def decode_reply(self, message: can.Message, expected_command: int) -> BfrReply | None:
        """Return None for unrelated/malformed frames. Do not guess NACK semantics."""
        if (message.arbitration_id != self.response_id or message.is_extended_id
                or message.is_fd or message.is_remote_frame or message.is_error_frame):
            return None
        data = bytes(message.data)
        if len(data) < 2 or data[0] not in (CMD_ACK, CMD_NACK) or data[1] != expected_command:
            return None
        return BfrReply(acknowledged=data[0] == CMD_ACK,
                        command=data[1], payload=data[2:])

    def verify_classic(self, image_size: int, crc32: int) -> can.Message:
        """Intentionally unavailable: CLI's payload has 9 bytes (FD only).

        VCU bootloader team must specify how size+CRC are encoded across one
        or more 8-byte Classic CAN frames. Never truncate that payload.
        """
        raise NotImplementedError('TBD_VCU_VERIFY: define 8-byte Classic CAN verification framing')

    def erase_inactive_slot(self, slot: int) -> can.Message:
        """Intentionally unavailable: existing CLI has no VCU slot field."""
        raise NotImplementedError('TBD_VCU_SLOTS: confirm active slot and define safe inactive-slot erase')
