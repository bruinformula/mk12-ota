"""MK12 OTA host library. Wire format is currently SIMULATION ONLY."""

from .bfr_cli_protocol import BfrCliProtocol
from .client import OtaClient, TransferReport
from .connection import BusConfig
from .errors import (
    AcknowledgementTimeout,
    CommunicationError,
    FirmwareError,
    IncompleteProtocolError,
    OtaError,
    RemoteRejected,
    UnsafeProtocolError,
)
from .firmware import FirmwareImage
from .protocol import DemoProtocol
from .rate_limiter import CanRateLimiter
from .transport import ReliableTransport, RetryPolicy

__all__ = [
    "AcknowledgementTimeout", "BfrCliProtocol", "BusConfig", "CanRateLimiter",
    "CommunicationError", "DemoProtocol", "FirmwareError", "FirmwareImage",
    "IncompleteProtocolError", "OtaClient", "OtaError", "ReliableTransport",
    "RemoteRejected", "RetryPolicy", "TransferReport", "UnsafeProtocolError",
]
