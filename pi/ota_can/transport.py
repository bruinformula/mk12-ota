"""Stop-and-wait application-level ACKs, timeouts, BUSY, and bounded retries."""

from dataclasses import dataclass
import logging
import threading
import time
import can

from .errors import AcknowledgementTimeout, CommunicationError, RemoteRejected
from .protocol import Operation, ProtocolCodec, ReplyKind
from .rate_limiter import CanRateLimiter

LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class RetryPolicy:
    ack_timeout: float = 1.0
    max_retries: int = 3  # Additional attempts after the first try.
    busy_delay: float = 0.05
    send_timeout: float = 1.0

    def __post_init__(self) -> None:
        if self.ack_timeout <= 0 or self.send_timeout <= 0:
            raise ValueError("Timeouts must be positive")
        if self.max_retries < 0 or self.busy_delay < 0:
            raise ValueError("max_retries and busy_delay cannot be negative")


class ReliableTransport:
    """Sends one command at a time and waits for the corresponding response.

    IMPORTANT: This object must be the *only consumer* of bus.recv() while a
    transfer is active. Do not add a competing CAN reader without a dispatcher.
    Multiple callers are serialized by a lock.
    """

    def __init__(
        self,
        bus: can.BusABC,
        protocol: ProtocolCodec,
        limiter: CanRateLimiter,
        retry: RetryPolicy = RetryPolicy(),
    ) -> None:
        self.bus = bus
        self.protocol = protocol
        self.limiter = limiter
        self.retry = retry
        self.retries_used = 0
        self._lock = threading.RLock()

    def request(self, message: can.Message, operation: Operation, sequence: int = 0) -> None:
        """Return after ACK. Raise after NACK, CAN driver error, or timeout.

        Ignored frames consume time from the current *absolute* deadline; they
        do not extend the ACK timeout. Only the protocol decoder knows which
        response bytes match the outstanding request.
        """
        with self._lock:
            last_failure = None
            for attempt in range(self.retry.max_retries + 1):
                if attempt:
                    self.retries_used += 1
                    LOG.warning("Retry %d for %s seq=%d", attempt, operation.value, sequence)
                try:
                    self.limiter.send(
                        self.bus,
                        message,
                        expected_reply_bytes=self.protocol.max_reply_bytes,
                        send_timeout=self.retry.send_timeout,
                    )
                except can.CanError as exc:
                    # The adapter may have accepted a frame before reporting
                    # failure; remote commands MUST be idempotent.
                    last_failure = CommunicationError(f"CAN send failed: {exc}")
                    continue

                deadline = time.monotonic() + self.retry.ack_timeout
                busy = False
                while True:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    try:
                        received = self.bus.recv(timeout=remaining)
                    except can.CanError as exc:
                        raise CommunicationError(f"CAN receive failed: {exc}") from exc
                    if received is None:
                        break
                    response = self.protocol.parse_reply(received, operation, sequence)
                    if response is None:
                        continue
                    if response.kind is ReplyKind.ACK:
                        return
                    if response.kind is ReplyKind.NACK:
                        # NACK is fatal here. Production semantics TBD_BFR_CLI.
                        raise RemoteRejected(operation.value, sequence, response.error_code)
                    if response.kind is ReplyKind.BUSY:
                        busy = True
                        break

                if busy:
                    last_failure = AcknowledgementTimeout(
                        f"VCU remained BUSY during {operation.value} seq={sequence}"
                    )
                    if attempt < self.retry.max_retries:
                        time.sleep(self.retry.busy_delay)
                else:
                    last_failure = AcknowledgementTimeout(
                        f"No ACK for {operation.value} seq={sequence} "
                        f"after {self.retry.ack_timeout:g} seconds per attempt"
                    )
            assert last_failure is not None
            raise last_failure
