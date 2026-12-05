"""High-level firmware transfer orchestration (simulation protocol only today)."""

from dataclasses import dataclass
from pathlib import Path
from collections.abc import Callable
import math
import time
import can

from .errors import FirmwareError, UnsafeProtocolError
from .firmware import DEFAULT_MAX_IMAGE_BYTES, FirmwareImage
from .protocol import DemoProtocol, Operation, ProtocolCodec
from .transport import ReliableTransport


@dataclass(frozen=True)
class TransferReport:
    image_size: int
    image_crc32: int
    blocks_acked: int
    retries_used: int
    elapsed_seconds: float
    target_slot: int


class OtaClient:
    """Transfer a .bin to a simulated bootloader with per-command ACKs.

    Explicit safety gate: DemoProtocol may run only on python-can VirtualBus.
    No active-slot change, car update-mode request, or real flash erase/write is
    implemented here. Production requires agreed bfr-cli protocol + safety work.
    """

    def __init__(
        self,
        transport: ReliableTransport,
        *,
        max_image_bytes: int = DEFAULT_MAX_IMAGE_BYTES,
    ) -> None:
        if max_image_bytes <= 0:
            raise ValueError("max_image_bytes must be positive")
        if isinstance(transport.protocol, DemoProtocol):
            # Protect against accidentally sending placeholder IDs/opcodes on
            # a real vehicle bus. BOTH the demo codec and VirtualBus required.
            from can.interfaces.virtual import VirtualBus

            if not isinstance(transport.bus, VirtualBus):
                raise UnsafeProtocolError(
                    "DemoProtocol requires a python-can VirtualBus. "
                    "Never transmit its placeholder IDs on physical CAN."
                )
        elif not isinstance(transport.protocol, ProtocolCodec) or transport.protocol.simulation_only:
            raise UnsafeProtocolError("Unknown or unsupported protocol implementation")
        self.transport = transport
        self.max_image_bytes = max_image_bytes

    def transfer_file(
        self,
        path: str | Path,
        *,
        target_slot: int = 1,
        on_progress: Callable[[int, int], None] | None = None,
    ) -> TransferReport:
        image = FirmwareImage.from_file(path, max_bytes=self.max_image_bytes)
        return self.transfer_image(image, target_slot=target_slot, on_progress=on_progress)

    def transfer_image(
        self,
        image: FirmwareImage,
        *,
        target_slot: int = 1,
        on_progress: Callable[[int, int], None] | None = None,
    ) -> TransferReport:
        """BEGIN -> sequential DATA blocks -> FINISH/CRC check.

        If any command fails, stop immediately; do not send FINISH. This does
        NOT select a boot slot or reboot the MCU. A successful FINISH ACK only
        means the simulated bootloader checked image length and CRC32.
        """
        if image.size > self.max_image_bytes:
            raise FirmwareError("Image exceeds configured size limit")
        proto = self.transport.protocol
        if proto.chunk_size <= 0:
            raise ValueError("Invalid protocol chunk size")
        total = math.ceil(image.size / proto.chunk_size)
        if total > proto.max_sequence + 1:
            raise FirmwareError("Image contains more blocks than protocol can number")
        retries_before = self.transport.retries_used
        start = time.monotonic()

        self.transport.request(proto.encode_begin(image.size, target_slot), Operation.BEGIN)
        for number, chunk in image.chunks(proto.chunk_size):
            self.transport.request(proto.encode_data(number, chunk), Operation.DATA, number)
            if on_progress:
                on_progress(number + 1, total)
        self.transport.request(proto.encode_finish(image.crc32), Operation.FINISH)

        return TransferReport(
            image_size=image.size,
            image_crc32=image.crc32,
            blocks_acked=total,
            retries_used=self.transport.retries_used - retries_before,
            elapsed_seconds=time.monotonic() - start,
            target_slot=target_slot,
        )
