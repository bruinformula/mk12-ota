from rate_limiter import CanRateLimiter
import time
import can

# Example CAN IDs (not official Bruin Formula IDs)
CAN_ID_DATA = 0x300
CAN_ID_ACK = 0x301

limiter = CanRateLimiter(
    bitrate=500_000,
    max_load=0.10
)


def send_with_ack(bus, block_number, data, timeout=1.0):
    """
    Sends one firmware block and waits for its ACK.

    Returns True if acknowledged, False if timed out.
    """

    if not 0 <= block_number <= 255:
        raise ValueError("Block number must fit in one byte")

    if len(data) > 7:
        raise ValueError("Maximum 7 data bytes per frame")

    # First byte = block number
    # Remaining bytes = firmware data
    message = can.Message(
        arbitration_id=CAN_ID_DATA,
        data=[block_number] + list(data),
        is_extended_id=False
    )

    limiter.send(bus, message)
    print(f"Pi: Sent block {block_number}")

    # Calculate an absolute deadline
    deadline = time.monotonic() + timeout

    while True:
        remaining = deadline - time.monotonic()

        if remaining <= 0:
            print("Pi: ACK timeout")
            return False

        response = bus.recv(timeout=remaining)

        if response is None:
            print("Pi: ACK timeout")
            return False

        # Check both the CAN ID and acknowledged block number
        if (
            response.arbitration_id == CAN_ID_ACK
            and not response.is_extended_id
            and len(response.data) == 1
            and response.data[0] == block_number
        ):
            print(f"Pi: Received ACK for block {block_number}")
            return True

def send_with_retry(bus, block_number, data, max_retries=3, timeout=1.0):
    """
    Sends a firmware block and retries if no ACK is received.

    max_retries specifies the number of additional attempts
    after the first transmission.
    """

    for retry in range(max_retries + 1):
        print(f"Pi: Attempt {retry + 1} for block {block_number}")

        success = send_with_ack(
            bus=bus,
            block_number=block_number,
            data=data,
            timeout=timeout
        )

        if success:
            return True

        if retry < max_retries:
            print(f"Pi: Retrying block {block_number}...")

    print(f"Pi: Block {block_number} failed after all attempts")
    return False
