"""Domain-specific exceptions for OTA transport failures."""


class OtaError(Exception):
    """Base class for expected OTA failures."""


class UnsafeProtocolError(OtaError):
    """Attempt to use the simulation protocol on a non-virtual bus."""


class IncompleteProtocolError(OtaError):
    """Required bfr-cli/VCU protocol details have not been implemented."""


class FirmwareError(OtaError):
    """Firmware image is empty, too large, or invalid."""


class CommunicationError(OtaError):
    """The CAN driver failed to send or receive a frame."""


class AcknowledgementTimeout(OtaError):
    """No matching application-level response arrived after retries."""


class RemoteRejected(OtaError):
    """The remote bootloader explicitly rejected an operation."""

    def __init__(self, operation: str, sequence: int, error_code: int):
        self.operation = operation
        self.sequence = sequence
        self.error_code = error_code
        super().__init__(
            f"VCU rejected {operation} seq={sequence} "
            f"(error code 0x{error_code:02X})"
        )
