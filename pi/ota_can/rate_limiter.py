"""Conservative software pacing for classic CAN OTA traffic.

IMPORTANT: This limits requests submitted by this one Python sender. It cannot
measure the other nodes' traffic, enforce an on-wire QoS guarantee, or prevent
transmit queue bursts inside a hardware adapter. Test R14 on the actual bus.
"""

import math
import threading
import time
from collections.abc import Callable
import can


def estimated_classic_can_bits(payload_length: int, extended: bool = False) -> int:
    """Conservative estimated frame length, including intermission/bit stuffing.

    Standard: 47 + 8*n fixed/data bits; extended: 67 + 8*n.
    Additional stuff-bit allowance is a conservative upper estimate over the
    stuffable region. This is for *pacing*, not exact bus utilization telemetry.
    """
    if not 0 <= payload_length <= 8:
        raise ValueError("Classic CAN payload must contain 0 through 8 bytes")
    base = (67 if extended else 47) + 8 * payload_length
    stuffable = (54 if extended else 34) + 8 * payload_length
    return base + math.ceil(stuffable / 4)


class CanRateLimiter:
    def __init__(
        self,
        *,
        bitrate: int = 500_000,
        max_load: float = 0.10,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if bitrate <= 0:
            raise ValueError("bitrate must be positive")
        if not 0.0 < max_load <= 1.0:
            raise ValueError("max_load must be in (0, 1]")
        self.bitrate = bitrate
        self.max_load = max_load
        self._clock = clock
        self._sleep = sleep
        self._next_send_time = 0.0
        self._lock = threading.Lock()

    def send(
        self,
        bus: can.BusABC,
        message: can.Message,
        *,
        expected_reply_bytes: int = 0,
        send_timeout: float = 1.0,
    ) -> None:
        """Wait for budget, then enqueue one frame with python-can.

        Set expected_reply_bytes to reserve estimated bus time for one VCU
        response per request (including BUSY/NACK possibilities). Every retry
        incurs another charge. The clock is updated after bus.send returns;
        when driver send is asynchronous, this is *not* a wire timestamp.
        """
        if message.is_fd or message.is_remote_frame or message.is_error_frame:
            raise ValueError("This library supports only Classic CAN data frames")
        if len(message.data) > 8:
            raise ValueError("Classic CAN supports no more than 8 data bytes")
        cost_bits = estimated_classic_can_bits(
            len(message.data), message.is_extended_id
        )
        if expected_reply_bytes:
            cost_bits += estimated_classic_can_bits(
                expected_reply_bytes, message.is_extended_id
            )
        spacing = cost_bits / (self.bitrate * self.max_load)

        # Serializes multiple callers that share this limiter. The receiving
        # loop must still have one owner; see ReliableTransport documentation.
        with self._lock:
            remaining = self._next_send_time - self._clock()
            if remaining > 0:
                self._sleep(remaining)
            bus.send(message, timeout=send_timeout)
            self._next_send_time = self._clock() + spacing
